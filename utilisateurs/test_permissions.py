from django.test import TestCase, Client
from django.urls import reverse
from .models import Utilisateur

class RolePermissionsRG11TestCase(TestCase):
    """
    Validation automatisée de la Règle de Gestion RG11 :
    'Les utilisateurs ne peuvent accéder qu'aux fonctions autorisées selon leur rôle'.
    """
    def setUp(self):
        self.client = Client()

        # Création des utilisateurs avec leurs rôles distincts
        self.admin = Utilisateur.objects.create_user(
            username='user_admin', password='Password123!', role=Utilisateur.Role.ADMIN
        )
        self.pharmacien = Utilisateur.objects.create_user(
            username='user_pharma', password='Password123!', role=Utilisateur.Role.PHARMACIEN
        )
        self.stockiste = Utilisateur.objects.create_user(
            username='user_stock', password='Password123!', role=Utilisateur.Role.GESTIONNAIRE_STOCK
        )
        self.caissier = Utilisateur.objects.create_user(
            username='user_caisse', password='Password123!', role=Utilisateur.Role.CAISSIER
        )
        self.gestionnaire = Utilisateur.objects.create_user(
            username='user_gestion', password='Password123!', role=Utilisateur.Role.RESPONSABLE_GESTION
        )

    def test_non_authentifie_redirige_vers_login(self):
        """Un utilisateur anonyme doit être redirigé vers la page de connexion."""
        endpoints = [
            reverse('ventes:pos'),
            reverse('achats:commande_create'),
            reverse('medicaments:medicament_create'),
            reverse('rapports:dashboard'),
        ]
        for url in endpoints:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn(reverse('login'), response.url)

    def test_caissier_restrictions(self):
        """
        Le Caissier a accès à la Caisse (POS) et aux ventes,
        mais est STRICTEMENT INTERDIT d'accès aux achats, modification catalogue et rapports financiers (RG11).
        """
        self.client.force_login(self.caissier)

        # Autorisé : Caisse POS et historique
        self.assertEqual(self.client.get(reverse('ventes:pos')).status_code, 200)
        self.assertEqual(self.client.get(reverse('ventes:vente_list')).status_code, 200)

        # Interdit : Création de commande fournisseur (403)
        self.assertEqual(self.client.get(reverse('achats:commande_create')).status_code, 403)
        # Interdit : Ajout / modification de médicament (403)
        self.assertEqual(self.client.get(reverse('medicaments:medicament_create')).status_code, 403)
        # Interdit : Ajout de fournisseur (403)
        self.assertEqual(self.client.get(reverse('partenaires:fournisseur_create')).status_code, 403)
        # Interdit : Rapports & PDF de gestion financière (403)
        self.assertEqual(self.client.get(reverse('rapports:rapports_hub')).status_code, 403)

    def test_stockiste_restrictions(self):
        """
        Le Gestionnaire de stock a accès aux approvisionnements, réceptions et fournisseurs,
        mais est STRICTEMENT INTERDIT de caisse/vente et modification des fiches médicaments.
        """
        self.client.force_login(self.stockiste)

        # Autorisé : Commandes et réceptions
        self.assertEqual(self.client.get(reverse('achats:commande_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('achats:commande_create')).status_code, 200)
        self.assertEqual(self.client.get(reverse('partenaires:fournisseur_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('partenaires:fournisseur_create')).status_code, 200)

        # Interdit : Caisse POS (403)
        self.assertEqual(self.client.get(reverse('ventes:pos')).status_code, 403)
        # Interdit : Création de médicament (réservé au Pharmacien/Admin) (403)
        self.assertEqual(self.client.get(reverse('medicaments:medicament_create')).status_code, 403)
        # Interdit : Centre de rapports financiers (403)
        self.assertEqual(self.client.get(reverse('rapports:rapports_hub')).status_code, 403)

    def test_gestionnaire_restrictions(self):
        """
        Le Responsable de gestion a accès au tableau de bord, aux rapports et aux historiques en lecture,
        mais ne peut PAS vendre au comptoir ni passer des commandes opérationnelles.
        """
        self.client.force_login(self.gestionnaire)

        # Autorisé : Tableau de bord et rapports
        self.assertEqual(self.client.get(reverse('rapports:dashboard')).status_code, 200)
        self.assertEqual(self.client.get(reverse('rapports:rapports_hub')).status_code, 200)
        self.assertEqual(self.client.get(reverse('ventes:vente_list')).status_code, 200)
        self.assertEqual(self.client.get(reverse('achats:commande_list')).status_code, 200)

        # Interdit : Caisse POS opérationnelle (403)
        self.assertEqual(self.client.get(reverse('ventes:pos')).status_code, 403)
        # Interdit : Création de commande fournisseur (403)
        self.assertEqual(self.client.get(reverse('achats:commande_create')).status_code, 403)
        # Interdit : Création de médicament (403)
        self.assertEqual(self.client.get(reverse('medicaments:medicament_create')).status_code, 403)

    def test_pharmacien_et_admin_acces_complet(self):
        """
        Le Pharmacien et l'Administrateur disposent des habilitations sur l'ensemble des modules métier.
        """
        for user in [self.pharmacien, self.admin]:
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse('medicaments:medicament_create')).status_code, 200)
            self.assertEqual(self.client.get(reverse('achats:commande_create')).status_code, 200)
            self.assertEqual(self.client.get(reverse('ventes:pos')).status_code, 200)
            self.assertEqual(self.client.get(reverse('rapports:dashboard')).status_code, 200)
            self.assertEqual(self.client.get(reverse('rapports:rapports_hub')).status_code, 200)
