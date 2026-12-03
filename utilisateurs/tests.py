from django.test import TestCase, Client
from django.urls import reverse
from .models import Utilisateur, JournalAudit

class AuthentificationTestCase(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = Utilisateur.objects.create_user(
            username='testpharma',
            email='test@pharma.local',
            password='Password123!',
            role=Utilisateur.Role.PHARMACIEN
        )

    def test_login_page_renders(self):
        """Vérifie l'affichage de la page de connexion."""
        response = self.client.get(reverse('login'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'utilisateurs/login.html')

    def test_login_success(self):
        """Vérifie qu'un utilisateur avec bons identifiants se connecte avec succès."""
        response = self.client.post(reverse('login'), {
            'username': 'testpharma',
            'password': 'Password123!'
        })
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('home'))
        
        # Vérification de l'enregistrement de l'audit (RG09)
        audit = JournalAudit.objects.filter(utilisateur=self.user).first()
        self.assertIsNotNone(audit)
        self.assertIn("Connexion réussie", audit.description)

    def test_login_invalid_credentials(self):
        """Vérifie le rejet des mauvais identifiants."""
        response = self.client.post(reverse('login'), {
            'username': 'testpharma',
            'password': 'WrongPassword!'
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Identifiant ou mot de passe incorrect")

    def test_login_inactive_user(self):
        """Un compte désactivé ne doit pas pouvoir se connecter."""
        self.user.est_actif_metier = False
        self.user.save()

        response = self.client.post(reverse('login'), {
            'username': 'testpharma',
            'password': 'Password123!'
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Ce compte utilisateur a été désactivé")

    def test_logout(self):
        """Vérifie la déconnexion et la redirection vers login."""
        self.client.login(username='testpharma', password='Password123!')
        response = self.client.get(reverse('logout'))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('login'))

    def test_profil_authenticated(self):
        """Vérifie l'accès à la page de profil pour un utilisateur connecté."""
        self.client.login(username='testpharma', password='Password123!')
        response = self.client.get(reverse('utilisateurs:profil'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'utilisateurs/profil.html')
        self.assertContains(response, "Pharmacien Responsable")

    def test_racine_redirige_vers_login_au_premier_lancement(self):
        """Au premier lancement sans session, la racine '/' doit rediriger vers '/login/'."""
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('login'))

    def test_register_page_renders(self):
        """Vérifie l'affichage de la page d'inscription."""
        response = self.client.get(reverse('register'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'utilisateurs/register.html')

    def test_register_success(self):
        """Vérifie la création d'un nouvel utilisateur via le formulaire d'inscription."""
        data = {
            'username': 'nouveau_caissier',
            'first_name': 'Hery',
            'last_name': 'Rabe',
            'email': 'hery@pharmagest.local',
            'telephone': '0341234567',
            'role': Utilisateur.Role.CAISSIER,
            'password1': 'MonSuperPass123!',
            'password2': 'MonSuperPass123!',
        }
        response = self.client.post(reverse('register'), data)
        self.assertEqual(response.status_code, 302)
        self.assertRedirects(response, reverse('ventes:pos'))

        # Vérification en base
        created_user = Utilisateur.objects.filter(username='nouveau_caissier').first()
        self.assertIsNotNone(created_user)
        self.assertEqual(created_user.role, Utilisateur.Role.CAISSIER)
        self.assertEqual(created_user.first_name, 'Hery')

        # Vérification audit
        audit = JournalAudit.objects.filter(utilisateur=created_user, action=JournalAudit.Action.CREATION).first()
        self.assertIsNotNone(audit)

    def test_register_password_mismatch(self):
        """Vérifie le rejet si les mots de passe ne correspondent pas."""
        data = {
            'username': 'user_erreur',
            'first_name': 'Test',
            'last_name': 'Erreur',
            'email': 'err@pharmagest.local',
            'role': Utilisateur.Role.CAISSIER,
            'password1': 'Pass123!',
            'password2': 'DifferentPass456!',
        }
        response = self.client.post(reverse('register'), data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Utilisateur.objects.filter(username='user_erreur').exists())

