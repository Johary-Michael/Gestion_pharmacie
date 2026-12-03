from django.test import TestCase, Client
from django.urls import reverse
from .models import Fournisseur
from utilisateurs.models import Utilisateur

class FournisseursTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.stockiste = Utilisateur.objects.create_user(
            username='stock_test',
            password='Password123!',
            role=Utilisateur.Role.GESTIONNAIRE_STOCK
        )
        self.client.force_login(self.stockiste)

        self.fourn = Fournisseur.objects.create(
            nom_ou_raison_sociale="Grossiste Sante",
            telephone="0341234567",
            est_actif=True
        )

    def test_liste_fournisseurs(self):
        response = self.client.get(reverse('partenaires:fournisseur_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Grossiste Sante")

    def test_detail_fournisseur(self):
        response = self.client.get(reverse('partenaires:fournisseur_detail', kwargs={'pk': self.fourn.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Grossiste Sante")

    def test_toggle_statut_fournisseur(self):
        # Désactivation douce sans suppression d'historique
        response = self.client.get(reverse('partenaires:fournisseur_toggle_statut', kwargs={'pk': self.fourn.pk}))
        self.assertEqual(response.status_code, 302)
        self.fourn.refresh_from_db()
        self.assertFalse(self.fourn.est_actif)
