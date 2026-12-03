from decimal import Decimal
import datetime
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone

from medicaments.models import Medicament, Categorie
from partenaires.models import Fournisseur
from stock.models import LotStock
from achats.models import CommandeAchat, LigneCommandeAchat, ReceptionAchat, LigneReceptionAchat
from ventes.models import Vente, LigneVente, RetourVente, LigneRetourVente
from utilisateurs.models import Utilisateur


class RapportsEtPDFTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = Utilisateur.objects.create_user(
            username="pharmacien_test",
            password="password123",
            role=Utilisateur.Role.PHARMACIEN
        )
        self.client.force_login(self.user)

        self.categorie = Categorie.objects.create(nom="Antalgique", description="Antalgiques")
        self.med = Medicament.objects.create(
            nom_commercial="Paracétamol 500mg",
            code_barres="1234567890123",
            categorie=self.categorie,
            forme=Medicament.FormePharmaceutique.COMPRIME,
            prix_achat_reference=Decimal("800.00"),
            prix_vente_standard=Decimal("1500.00"),
            seuil_alerte=10
        )
        self.lot = LotStock.objects.create(
            medicament=self.med,
            numero_lot="LOT-TEST-001",
            date_fabrication=timezone.now().date() - datetime.timedelta(days=30),
            date_peremption=timezone.now().date() + datetime.timedelta(days=60),
            quantite_initiale=100,
            quantite_restante=100,
            prix_achat_unitaire=Decimal("800.00")
        )

        self.fournisseur = Fournisseur.objects.create(
            nom_ou_raison_sociale="Grossiste Pharma Test",
            telephone="0340000000"
        )
        self.commande = CommandeAchat.objects.create(
            fournisseur=self.fournisseur,
            cree_par=self.user,
            statut=CommandeAchat.StatutCommande.COMMANDEE
        )
        self.ligne_cmd = LigneCommandeAchat.objects.create(
            commande=self.commande,
            medicament=self.med,
            quantite_commandee=50,
            prix_achat_unitaire=Decimal("800.00")
        )
        self.reception = ReceptionAchat.objects.create(
            commande=self.commande,
            fournisseur=self.fournisseur,
            receptionnaire=self.user,
            numero_bl_fournisseur="BL-999"
        )
        self.ligne_rec = LigneReceptionAchat.objects.create(
            reception=self.reception,
            medicament=self.med,
            quantite_recue=50,
            prix_achat_unitaire=Decimal("800.00"),
            numero_lot="LOT-TEST-REC-1",
            date_fabrication=timezone.now().date() - datetime.timedelta(days=10),
            date_peremption=timezone.now().date() + datetime.timedelta(days=300),
            lot_stock=self.lot
        )

        self.vente = Vente.objects.create(
            caissier=self.user,
            mode_paiement=Vente.ModePaiement.ESPECES,
            montant_total=Decimal("3000.00"),
            montant_recu=Decimal("5000.00"),
            monnaie_rendue=Decimal("2000.00"),
            statut=Vente.StatutVente.VALIDEE
        )
        self.ligne_vente = LigneVente.objects.create(
            vente=self.vente,
            medicament=self.med,
            lot=self.lot,
            quantite=2,
            prix_unitaire=Decimal("1500.00"),
            sous_total=Decimal("3000.00")
        )

        self.retour = RetourVente.objects.create(
            vente=self.vente,
            operateur=self.user,
            motif="Annulation test",
            montant_total_rembourse=Decimal("1500.00"),
            remis_en_stock=True
        )
        self.ligne_retour = LigneRetourVente.objects.create(
            retour=self.retour,
            ligne_vente=self.ligne_vente,
            medicament=self.med,
            lot=self.lot,
            quantite_retournee=1,
            prix_unitaire=Decimal("1500.00"),
            sous_total=Decimal("1500.00"),
            remis_en_stock=True
        )

    def test_dashboard_accessible_et_kpi(self):
        """Vérifie que le dashboard charge correctement avec tous les indicateurs."""
        response = self.client.get(reverse('rapports:dashboard'))
        self.assertEqual(response.status_code, 200)
        self.assertIn('recette_jour', response.context)
        self.assertIn('ca_30j', response.context)
        self.assertIn('marge_brute', response.context)
        self.assertIn('total_meds', response.context)
        self.assertIn('chart_labels_7j', response.context)

    def test_rapports_hub_accessible(self):
        """Vérifie l'accès au centre de téléchargement de rapports."""
        response = self.client.get(reverse('rapports:rapports_hub'))
        self.assertEqual(response.status_code, 200)

    def test_generer_pdf_recu_vente(self):
        """Vérifie la génération du reçu de caisse PDF."""
        url = reverse('rapports:pdf_recu_vente', args=[self.vente.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_generer_pdf_bon_commande(self):
        """Vérifie la génération du bon de commande d'achat PDF."""
        url = reverse('rapports:pdf_commande', args=[self.commande.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_generer_pdf_bon_reception(self):
        """Vérifie la génération du bon de réception PDF."""
        url = reverse('rapports:pdf_reception', args=[self.reception.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_generer_pdf_rapport_stock(self):
        """Vérifie la génération du rapport d'inventaire complet PDF."""
        url = reverse('rapports:pdf_rapport_stock')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_generer_pdf_rapport_peremptions(self):
        """Vérifie la génération du rapport d'alerte péremptions PDF."""
        url = reverse('rapports:pdf_rapport_peremptions')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))

    def test_generer_pdf_avoir_retour(self):
        """Vérifie la génération du bon d'avoir / retour PDF."""
        url = reverse('rapports:pdf_avoir_retour', args=[self.retour.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['Content-Type'], 'application/pdf')
        self.assertTrue(response.content.startswith(b'%PDF'))

