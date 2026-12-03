from decimal import Decimal
import datetime
from django.test import TestCase, Client
from django.urls import reverse
from .models import Categorie, Medicament
from stock.models import LotStock
from utilisateurs.models import Utilisateur

class MedicamentsCRUDTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.pharmacien = Utilisateur.objects.create_user(
            username='pharma_test',
            password='Password123!',
            role=Utilisateur.Role.PHARMACIEN
        )
        self.client.force_login(self.pharmacien)

        self.cat_antalgique = Categorie.objects.create(nom="Antalgiques", description="Douleurs et fièvres")
        self.cat_antibiotique = Categorie.objects.create(nom="Antibiotiques", description="Bactéries")
        
        self.med1 = Medicament.objects.create(
            nom_commercial="Paracétamol 1000mg",
            denomination_commune="Paracétamol",
            categorie=self.cat_antalgique,
            forme=Medicament.FormePharmaceutique.COMPRIME,
            dosage="1000 mg",
            laboratoire="Biogaran",
            code_barres="1234567890123",
            prix_achat_reference=Decimal("1500.00"),
            prix_vente_standard=Decimal("2500.00"),
            seuil_alerte=10
        )

    def test_liste_medicaments_et_filtres(self):
        """Vérifie la page liste et le filtrage par recherche."""
        response = self.client.get(reverse('medicaments:medicament_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Paracétamol 1000mg")
        
        # Recherche par code-barres
        response_search = self.client.get(reverse('medicaments:medicament_list') + '?q=1234567890123')
        self.assertEqual(response_search.status_code, 200)
        self.assertContains(response_search, "Paracétamol 1000mg")

    def test_detail_medicament(self):
        """Vérifie l'accès à la fiche détaillée d'un médicament."""
        response = self.client.get(reverse('medicaments:medicament_detail', kwargs={'pk': self.med1.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Caractéristiques")
        self.assertContains(response, "Lots de Stock")

    def test_validation_serveur_prix_negatif(self):
        """RG03 : Les prix négatifs doivent être rejetés par le formulaire."""
        data = {
            'nom_commercial': 'Test Invalide',
            'categorie': self.cat_antalgique.pk,
            'forme': Medicament.FormePharmaceutique.COMPRIME,
            'prix_achat_reference': '-500',
            'prix_vente_standard': '1000',
            'seuil_alerte': 5,
            'statut': 'ACTIF'
        }
        response = self.client.post(reverse('medicaments:medicament_create'), data)
        self.assertEqual(response.status_code, 200) # Re-rend le formulaire avec erreurs
        self.assertContains(response, "ne peut pas être négatif")

    def test_suppression_archivage_automatique_si_lots(self):
        """RG10 : Si un médicament possède des lots, la suppression devient un archivage."""
        LotStock.objects.create(
            medicament=self.med1,
            numero_lot="LOT-TEST-99",
            date_peremption=datetime.date.today() + datetime.timedelta(days=100),
            quantite_initiale=50,
            quantite_restante=50,
            prix_achat_unitaire=Decimal("1500.00")
        )
        # Tentative de suppression
        response = self.client.post(reverse('medicaments:medicament_delete', kwargs={'pk': self.med1.pk}), {'action_type': 'supprimer'})
        self.assertEqual(response.status_code, 302)
        
        # Le médicament doit toujours exister mais avec statut 'ARCHIVE'
        self.med1.refresh_from_db()
        self.assertEqual(self.med1.statut, Medicament.StatutMedicament.ARCHIVE)

    def test_blocage_suppression_categorie_avec_medicaments(self):
        """Module C : Empêcher la suppression d'une catégorie liée à un médicament."""
        response = self.client.post(reverse('medicaments:categorie_delete', kwargs={'pk': self.cat_antalgique.pk}))
        self.assertEqual(response.status_code, 302)
        # La catégorie ne doit pas être supprimée
        self.assertTrue(Categorie.objects.filter(pk=self.cat_antalgique.pk).exists())
