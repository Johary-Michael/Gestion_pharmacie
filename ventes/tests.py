from decimal import Decimal
import datetime
from django.test import TestCase, Client
from django.urls import reverse

from utilisateurs.models import Utilisateur
from medicaments.models import Categorie, Medicament
from stock.models import LotStock, MouvementStock
from ventes.models import Vente, LigneVente, RetourVente, LigneRetourVente

class VentesPOSTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.caissier = Utilisateur.objects.create_user(
            username="caissier_test",
            password="password123",
            role=Utilisateur.Role.CAISSIER
        )
        self.client.force_login(self.caissier)

        self.cat = Categorie.objects.create(nom="Antalgiques")
        self.med = Medicament.objects.create(
            nom_commercial="Doliprane 500mg",
            categorie=self.cat,
            prix_achat_reference=Decimal("1000.00"),
            prix_vente_standard=Decimal("1500.00"),
            seuil_alerte=10,
            code_barres="9998887776665"
        )

        today = datetime.date.today()
        # Lot 1 : expire dans 30 jours (FEFO prioritaire)
        self.lot_fefo = LotStock.objects.create(
            medicament=self.med,
            numero_lot="LOT-EXP-30J",
            date_peremption=today + datetime.timedelta(days=30),
            quantite_initiale=20,
            quantite_restante=20,
            prix_achat_unitaire=Decimal("1000.00")
        )
        # Lot 2 : expire dans 200 jours
        self.lot_secondaire = LotStock.objects.create(
            medicament=self.med,
            numero_lot="LOT-EXP-200J",
            date_peremption=today + datetime.timedelta(days=200),
            quantite_initiale=50,
            quantite_restante=50,
            prix_achat_unitaire=Decimal("1000.00")
        )

    def test_panier_ajouter_selectionne_lot_fefo(self):
        """L'ajout au panier doit sélectionner le lot expirant le plus tôt (FEFO)."""
        response = self.client.post(reverse('ventes:panier_ajouter'), {
            'medicament_id': self.med.pk,
            'quantite': '2'
        })
        self.assertEqual(response.status_code, 302)

        panier = self.client.session.get('panier', {})
        self.assertIn(str(self.med.pk), panier)
        item = panier[str(self.med.pk)]
        self.assertEqual(item['quantite'], 2)
        # Doit avoir sélectionné LOT-EXP-30J
        self.assertEqual(item['lot_id'], self.lot_fefo.pk)
        self.assertEqual(item['numero_lot'], "LOT-EXP-30J")

    def test_panier_scan_code_barres(self):
        """Le scan par code-barres doit retrouver le produit et l'ajouter au panier."""
        response = self.client.post(reverse('ventes:panier_ajouter'), {
            'code_barres': "9998887776665",
            'quantite': '1'
        })
        self.assertEqual(response.status_code, 302)
        panier = self.client.session.get('panier', {})
        self.assertIn(str(self.med.pk), panier)

    def test_validation_vente_diminue_stock_et_trace_rg06_rg12(self):
        """RG06, RG12 : La validation diminue le stock du lot exact, crée le mouvement et fige le prix."""
        # Préparation du panier
        self.client.post(reverse('ventes:panier_ajouter'), {
            'medicament_id': self.med.pk,
            'quantite': '3'
        })

        # Validation de la vente
        post_data = {
            'nom_client_comptoir': 'Client Test',
            'mode_paiement': 'ESPECES',
            'montant_recu': '5000.00',
        }
        response = self.client.post(reverse('ventes:vente_valider'), post_data)
        self.assertEqual(response.status_code, 302)

        # Vérification de la vente créée
        vente = Vente.objects.filter(nom_client_comptoir='Client Test').first()
        self.assertIsNotNone(vente)
        self.assertEqual(vente.montant_total, Decimal("4500.00")) # 3 x 1500
        self.assertEqual(vente.monnaie_rendue, Decimal("500.00")) # 5000 - 4500

        # Vérification du stock décrémenté sur le lot FEFO (20 - 3 = 17)
        self.lot_fefo.refresh_from_db()
        self.assertEqual(self.lot_fefo.quantite_restante, 17)

        # Vérification de la traçabilité dans MouvementStock
        mvt = MouvementStock.objects.filter(lot=self.lot_fefo, reference_document=vente.numero_vente).first()
        self.assertIsNotNone(mvt)
        self.assertEqual(mvt.type_mouvement, MouvementStock.TypeMouvement.SORTIE_VENTE)
        self.assertEqual(mvt.quantite, -3)
        self.assertEqual(mvt.quantite_avant, 20)
        self.assertEqual(mvt.quantite_apres, 17)

        # Vérification que le panier a été vidé après validation
        self.assertEqual(self.client.session.get('panier'), {})

    def test_interdiction_vendre_lot_perime_rg08(self):
        """RG08 : Si un médicament n'a que des lots périmés, la vente doit être rejetée."""
        med_perime = Medicament.objects.create(
            nom_commercial="Sirop Périmé",
            categorie=self.cat,
            prix_achat_reference=Decimal("2000.00"),
            prix_vente_standard=Decimal("3000.00"),
            seuil_alerte=5
        )
        LotStock.objects.create(
            medicament=med_perime,
            numero_lot="LOT-DEAD",
            date_peremption=datetime.date.today() - datetime.timedelta(days=10),
            quantite_initiale=10,
            quantite_restante=10,
            prix_achat_unitaire=Decimal("2000.00")
        )

        response = self.client.post(reverse('ventes:panier_ajouter'), {
            'medicament_id': med_perime.pk,
            'quantite': '1'
        })
        self.assertEqual(response.status_code, 302)
        panier = self.client.session.get('panier', {})
        # L'article ne doit PAS avoir été ajouté
        self.assertNotIn(str(med_perime.pk), panier)


class RetoursVentesTestCase(TestCase):
    """Module I : Retours et annulations avec opérations compensatoires traçables (RG11)."""
    def setUp(self):
        self.client = Client()
        self.caissier = Utilisateur.objects.create_user(
            username="pharmacien_retour",
            password="password123",
            role=Utilisateur.Role.PHARMACIEN
        )
        self.client.force_login(self.caissier)

        self.cat = Categorie.objects.create(nom="Antibiotiques")
        self.med = Medicament.objects.create(
            nom_commercial="Amoxicilline 500mg",
            categorie=self.cat,
            prix_achat_reference=Decimal("2000.00"),
            prix_vente_standard=Decimal("3500.00"),
            seuil_alerte=10,
            code_barres="1112223334445"
        )
        self.lot = LotStock.objects.create(
            medicament=self.med,
            numero_lot="LOT-AMOX-01",
            date_peremption=datetime.date.today() + datetime.timedelta(days=180),
            quantite_initiale=30,
            quantite_restante=30,
            prix_achat_unitaire=Decimal("2000.00")
        )

        # Création d'une vente initiale de 5 unités
        # Stock initial : 30 -> 25
        self.lot.quantite_restante = 25
        self.lot.save()

        self.vente = Vente.objects.create(
            caissier=self.caissier,
            nom_client_comptoir="Rakoto Jean",
            mode_paiement=Vente.ModePaiement.ESPECES,
            montant_total=Decimal("17500.00"),
            montant_recu=Decimal("20000.00"),
            monnaie_rendue=Decimal("2500.00"),
            statut=Vente.StatutVente.VALIDEE
        )
        self.ligne_vente = LigneVente.objects.create(
            vente=self.vente,
            medicament=self.med,
            lot=self.lot,
            quantite=5,
            prix_unitaire=Decimal("3500.00"),
            sous_total=Decimal("17500.00")
        )

    def test_annulation_totale_reintegre_stock_et_mouvement_compensatoire_rg11(self):
        """
        RG11 : Une annulation complète réintègre la quantité au lot d'origine,
        crée un MouvementStock RETOUR_CLIENT et passe la vente à ANNULEE.
        """
        url = reverse('ventes:retour_creer', args=[self.vente.pk])
        response = self.client.post(url, {
            'type_retour': RetourVente.TypeRetour.ANNULATION_COMPLETE,
            'motif': "Erreur d'ordonnance prescrite par le médecin",
            'mode_remboursement': Vente.ModePaiement.ESPECES,
            'remis_en_stock': 'on',
            f"qte_retour_{self.ligne_vente.pk}": "5"
        })
        self.assertEqual(response.status_code, 302)

        # 1. Vérification que le stock a été réintégré (25 + 5 = 30)
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.quantite_restante, 30)

        # 2. Vérification de la création du retour
        retour = RetourVente.objects.filter(vente=self.vente).first()
        self.assertIsNotNone(retour)
        self.assertEqual(retour.montant_total_rembourse, Decimal("17500.00"))
        self.assertTrue(retour.remis_en_stock)

        # 3. Vérification du MouvementStock compensatoire
        mvt = MouvementStock.objects.filter(
            lot=self.lot,
            reference_document=retour.numero_retour
        ).first()
        self.assertIsNotNone(mvt)
        self.assertEqual(mvt.type_mouvement, MouvementStock.TypeMouvement.RETOUR_CLIENT)
        self.assertEqual(mvt.quantite, 5)
        self.assertEqual(mvt.quantite_avant, 25)
        self.assertEqual(mvt.quantite_apres, 30)

        # 4. Vérification que la vente est marquée ANNULEE
        self.vente.refresh_from_db()
        self.assertEqual(self.vente.statut, Vente.StatutVente.ANNULEE)

    def test_retour_partiel_avec_produit_degrade_non_reintegre(self):
        """
        Si le produit retourné est dégradé/avarié, le stock vendable ne doit PAS augmenter.
        """
        url = reverse('ventes:retour_creer', args=[self.vente.pk])
        response = self.client.post(url, {
            'type_retour': RetourVente.TypeRetour.RETOUR_PARTIEL,
            'motif': "Boîte écrasée et comprimés altérés",
            'mode_remboursement': Vente.ModePaiement.ESPECES,
            # remis_en_stock NON coché
            f"qte_retour_{self.ligne_vente.pk}": "2"
        })
        self.assertEqual(response.status_code, 302)

        # Le stock du lot ne doit pas avoir augmenté (reste à 25)
        self.lot.refresh_from_db()
        self.assertEqual(self.lot.quantite_restante, 25)

        # Le montant remboursé pour 2 unités : 2 * 3500 = 7000 Ar
        retour = RetourVente.objects.filter(vente=self.vente).first()
        self.assertEqual(retour.montant_total_rembourse, Decimal("7000.00"))
        self.assertFalse(retour.remis_en_stock)

        # La vente reste VALIDEE car il reste 3 unités non retournées
        self.vente.refresh_from_db()
        self.assertEqual(self.vente.statut, Vente.StatutVente.VALIDEE)

        # Reste retournable vérifié
        self.ligne_vente.refresh_from_db()
        self.assertEqual(self.ligne_vente.quantite_restante_retournable, 3)

    def test_rejet_retour_quantite_excessive(self):
        """On ne peut pas retourner plus que la quantité achetée."""
        url = reverse('ventes:retour_creer', args=[self.vente.pk])
        response = self.client.post(url, {
            'type_retour': RetourVente.TypeRetour.RETOUR_PARTIEL,
            'motif': "Tentative retour frauduleux",
            'mode_remboursement': Vente.ModePaiement.ESPECES,
            'remis_en_stock': 'on',
            f"qte_retour_{self.ligne_vente.pk}": "99"  # Excède 5
        })
        self.assertEqual(response.status_code, 200)  # Réaffiche le formulaire avec erreur
        self.assertEqual(RetourVente.objects.count(), 0)

    def test_export_csv_retours(self):
        """Vérifie l'export CSV des retours."""
        # Créer d'abord un retour
        url_creer = reverse('ventes:retour_creer', args=[self.vente.pk])
        self.client.post(url_creer, {
            'type_retour': RetourVente.TypeRetour.ANNULATION_COMPLETE,
            'motif': "Test Export CSV",
            'mode_remboursement': Vente.ModePaiement.ESPECES,
            'remis_en_stock': 'on',
            f"qte_retour_{self.ligne_vente.pk}": "5"
        })
        self.assertEqual(RetourVente.objects.count(), 1)

        # Tester l'export CSV
        url_export = reverse('ventes:retour_export_csv')
        response = self.client.get(url_export)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'text/csv; charset=utf-8')
        content = response.content.decode('utf-8')
        self.assertIn("Numéro Retour", content)
        self.assertIn("Test Export CSV", content)

    def test_retour_list_view(self):
        """Vérifie l'affichage de la liste des retours."""
        url = reverse('ventes:retour_list')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'ventes/retour_list.html')


