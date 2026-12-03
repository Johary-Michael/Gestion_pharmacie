from decimal import Decimal
import datetime
from django.test import TestCase, Client
from django.urls import reverse

from utilisateurs.models import Utilisateur
from medicaments.models import Categorie, Medicament
from partenaires.models import Fournisseur
from stock.models import LotStock, MouvementStock
from achats.models import CommandeAchat, LigneCommandeAchat, ReceptionAchat, LigneReceptionAchat

class AchatsWorkflowTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = Utilisateur.objects.create_user(
            username="stock_manager",
            password="password123",
            role=Utilisateur.Role.GESTIONNAIRE_STOCK,
            is_staff=True
        )
        self.client.force_login(self.user)

        self.fournisseur = Fournisseur.objects.create(
            nom_ou_raison_sociale="Salama Central",
            telephone="0341122334"
        )
        self.cat = Categorie.objects.create(nom="Antalgiques")
        self.med = Medicament.objects.create(
            nom_commercial="Ibuprofène 400mg",
            categorie=self.cat,
            prix_achat_reference=Decimal("1200.00"),
            prix_vente_standard=Decimal("1800.00"),
            seuil_alerte=20
        )

    def test_commande_ne_modifie_pas_le_stock_rg04(self):
        """RG04 : La création et validation d'une commande ne modifie PAS le stock."""
        stock_initial = self.med.stock_total_disponible
        self.assertEqual(stock_initial, 0)

        # Création de la commande
        cmd = CommandeAchat.objects.create(
            fournisseur=self.fournisseur,
            cree_par=self.user,
            statut=CommandeAchat.StatutCommande.BROUILLON
        )
        LigneCommandeAchat.objects.create(
            commande=cmd,
            medicament=self.med,
            quantite_commandee=100,
            prix_achat_unitaire=Decimal("1200.00")
        )

        # Validation de la commande (passage à COMMANDEE)
        self.client.get(reverse('achats:commande_valider', kwargs={'pk': cmd.pk}))
        cmd.refresh_from_db()
        self.assertEqual(cmd.statut, CommandeAchat.StatutCommande.COMMANDEE)

        # Le stock doit toujours être strictement à 0
        self.med.refresh_from_db()
        self.assertEqual(self.med.stock_total_disponible, 0)

    def test_reception_augmente_stock_et_cree_lot_rg05(self):
        """RG05 : La réception réelle augmente le stock, crée le LotStock et le MouvementStock."""
        cmd = CommandeAchat.objects.create(
            fournisseur=self.fournisseur,
            cree_par=self.user,
            statut=CommandeAchat.StatutCommande.COMMANDEE
        )
        ligne = LigneCommandeAchat.objects.create(
            commande=cmd,
            medicament=self.med,
            quantite_commandee=50,
            prix_achat_unitaire=Decimal("1200.00")
        )

        # Réception de 50 unités avec lot et date de péremption
        today = datetime.date.today()
        exp_date = today + datetime.timedelta(days=365)

        post_data = {
            'numero_bl_fournisseur': 'BL-TEST-100',
            f'ligne_{ligne.pk}_quantite': '50',
            f'ligne_{ligne.pk}_lot': 'LOT-IBU-2026',
            f'ligne_{ligne.pk}_peremption': exp_date.strftime('%Y-%m-%d'),
            f'ligne_{ligne.pk}_prix': '1200.00',
        }

        response = self.client.post(
            reverse('achats:reception_creer', kwargs={'commande_pk': cmd.pk}),
            post_data
        )
        self.assertEqual(response.status_code, 302)

        # Vérification du Lot créé
        lot = LotStock.objects.get(numero_lot='LOT-IBU-2026', medicament=self.med)
        self.assertEqual(lot.quantite_restante, 50)
        self.assertEqual(lot.date_peremption, exp_date)

        # Vérification du stock disponible global du médicament
        self.med.refresh_from_db()
        self.assertEqual(self.med.stock_total_disponible, 50)

        # Vérification du Mouvement de stock créé (RG09)
        mvt = MouvementStock.objects.filter(lot=lot).first()
        self.assertIsNotNone(mvt)
        self.assertEqual(mvt.type_mouvement, MouvementStock.TypeMouvement.RECEPTION_ACHAT)
        self.assertEqual(mvt.quantite, 50)
        self.assertEqual(mvt.quantite_avant, 0)
        self.assertEqual(mvt.quantite_apres, 50)

        # Vérification du statut de la commande (100% reçue -> ENTIEREMENT_RECUE)
        cmd.refresh_from_db()
        self.assertEqual(cmd.statut, CommandeAchat.StatutCommande.ENTIEREMENT_RECUE)
