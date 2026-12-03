import datetime
from decimal import Decimal
from django.test import TestCase
from django.db.utils import IntegrityError
from django.core.exceptions import ValidationError
from utilisateurs.models import Utilisateur
from medicaments.models import Categorie, Medicament
from partenaires.models import Fournisseur
from stock.models import LotStock, MouvementStock

class StockFEFOTestCase(TestCase):
    def setUp(self):
        self.user = Utilisateur.objects.create_user(
            username="testadmin",
            password="password123",
            role=Utilisateur.Role.ADMIN
        )
        self.cat = Categorie.objects.create(nom="Antalgiques")
        self.fournisseur = Fournisseur.objects.create(
            nom_ou_raison_sociale="Grossiste Pharma",
            telephone="0340000000"
        )
        self.medicament = Medicament.objects.create(
            nom_commercial="Doliprane 1000mg",
            categorie=self.cat,
            prix_achat_reference=Decimal("2000.00"),
            prix_vente_standard=Decimal("3000.00"),
            seuil_alerte=20
        )
        today = datetime.date.today()
        # Lot A : expire dans 15 jours
        self.lot_proche = LotStock.objects.create(
            medicament=self.medicament,
            numero_lot="LOT-EXP-15J",
            fournisseur=self.fournisseur,
            date_peremption=today + datetime.timedelta(days=15),
            quantite_initiale=50,
            quantite_restante=50,
            prix_achat_unitaire=Decimal("2000.00")
        )
        # Lot B : expire dans 120 jours
        self.lot_lointain = LotStock.objects.create(
            medicament=self.medicament,
            numero_lot="LOT-EXP-120J",
            fournisseur=self.fournisseur,
            date_peremption=today + datetime.timedelta(days=120),
            quantite_initiale=100,
            quantite_restante=100,
            prix_achat_unitaire=Decimal("2000.00")
        )
        # Lot C : périmé depuis 5 jours (RG08)
        self.lot_perime = LotStock.objects.create(
            medicament=self.medicament,
            numero_lot="LOT-PERIME",
            fournisseur=self.fournisseur,
            date_peremption=today - datetime.timedelta(days=5),
            quantite_initiale=20,
            quantite_restante=20,
            prix_achat_unitaire=Decimal("2000.00")
        )

    def test_regle_fefo_ordre_et_exclusion_perimes(self):
        """Vérifie que la méthode FEFO ordonne par péremption proche et exclut les périmés (RG08)."""
        lots_fefo = list(LotStock.get_lots_disponibles_fefo(self.medicament))
        self.assertEqual(len(lots_fefo), 2)
        # Le premier lot doit être celui expirant dans 15 jours
        self.assertEqual(lots_fefo[0], self.lot_proche)
        # Le second lot doit être celui expirant dans 120 jours
        self.assertEqual(lots_fefo[1], self.lot_lointain)
        # Le lot périmé ne doit PAS figurer dans les lots vendables
        self.assertNotIn(self.lot_perime, lots_fefo)

    def test_stock_total_disponible_exclut_perimes(self):
        """Le stock total du médicament ne doit compter que les lots vendables non périmés."""
        # 50 (lot proche) + 100 (lot lointain) = 150 (les 20 du lot périmé sont exclus)
        self.assertEqual(self.medicament.stock_total_disponible, 150)

    def test_unicite_numero_lot_par_medicament(self):
        """Deux lots d'un même médicament ne peuvent pas avoir le même numéro."""
        with self.assertRaises(IntegrityError):
            LotStock.objects.create(
                medicament=self.medicament,
                numero_lot="LOT-EXP-15J",
                date_peremption=datetime.date.today() + datetime.timedelta(days=90),
                quantite_initiale=10,
                quantite_restante=10,
                prix_achat_unitaire=Decimal("2000.00")
            )
