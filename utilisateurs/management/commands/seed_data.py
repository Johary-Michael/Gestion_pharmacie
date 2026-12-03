import datetime
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from utilisateurs.models import Utilisateur
from medicaments.models import Categorie, Medicament
from partenaires.models import Fournisseur, Client
from stock.models import LotStock, MouvementStock

class Command(BaseCommand):
    help = "Initialise des données de test pour PharmaGest (utilisateurs par rôle, catégories, médicaments, fournisseurs, lots FEFO)"

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Création des utilisateurs avec rôles..."))
        
        users_data = [
            ("admin", "admin@pharmagest.local", "AdminPass123!", Utilisateur.Role.ADMIN, "Admin", "PharmaGest"),
            ("pharmacien", "pharmacien@pharmagest.local", "PharmaPass123!", Utilisateur.Role.PHARMACIEN, "Jean", "Rakoto"),
            ("stockiste", "stock@pharmagest.local", "StockPass123!", Utilisateur.Role.GESTIONNAIRE_STOCK, "Paul", "Rabe"),
            ("caissier", "caisse@pharmagest.local", "CaissePass123!", Utilisateur.Role.CAISSIER, "Aina", "Rasoa"),
            ("gestionnaire", "gestion@pharmagest.local", "GestionPass123!", Utilisateur.Role.RESPONSABLE_GESTION, "Hery", "Andria"),
        ]

        created_users = {}
        for username, email, password, role, first, last in users_data:
            user, created = Utilisateur.objects.get_or_create(
                username=username,
                defaults={
                    'email': email,
                    'role': role,
                    'first_name': first,
                    'last_name': last,
                    'is_staff': True,
                    'is_superuser': (role == Utilisateur.Role.ADMIN),
                }
            )
            if created:
                user.set_password(password)
                user.save()
                self.stdout.write(self.style.SUCCESS(f"  + Utilisateur créé: {username} ({role})"))
            else:
                self.stdout.write(f"  . Utilisateur existant: {username}")
            created_users[role] = user

        admin_user = created_users[Utilisateur.Role.ADMIN]

        self.stdout.write(self.style.NOTICE("Création des catégories de médicaments..."))
        cats_data = [
            ("Antalgiques & Antipyrétiques", "Médicaments contre la douleur et la fièvre"),
            ("Antibiotiques", "Traitements des infections bactériennes"),
            ("Anti-inflammatoires", "Réduction des inflammations aiguës et chroniques"),
            ("Cardiologie & Hypertension", "Traitements du système cardiovasculaire"),
            ("Vitamines & Compléments", "Nutriments, minéraux et toniques"),
        ]
        created_cats = {}
        for nom, desc in cats_data:
            cat, _ = Categorie.objects.get_or_create(nom=nom, defaults={'description': desc})
            created_cats[nom] = cat

        self.stdout.write(self.style.NOTICE("Création des fournisseurs..."))
        fournisseurs_data = [
            ("Salama Madagascar", "Centrale d'achat pharmaceutique", "0340000001", "contact@salama.mg"),
            ("Pharmalab Distribution", "Grossiste répartiteur", "0320000002", "contact@pharmalab.mg"),
            ("Sanofi Santé", "Laboratoire pharmaceutique international", "0330000003", "contact@sanofi.com"),
        ]
        created_fournisseurs = []
        for nom, contact, tel, mail in fournisseurs_data:
            fourn, _ = Fournisseur.objects.get_or_create(
                nom_ou_raison_sociale=nom,
                defaults={'contact_principal': contact, 'telephone': tel, 'email': mail}
            )
            created_fournisseurs.append(fourn)

        salama = created_fournisseurs[0]

        self.stdout.write(self.style.NOTICE("Création des clients de référence..."))
        Client.objects.get_or_create(
            nom="Client Comptoir Ordinaire",
            defaults={'telephone': 'N/A', 'adresse': 'Comptoir'}
        )
        Client.objects.get_or_create(
            nom="Dr. Randria Clinique",
            defaults={'telephone': '0341122334', 'email': 'contact@randria.mg'}
        )

        self.stdout.write(self.style.NOTICE("Création des médicaments et lots de test (FEFO)..."))
        today = datetime.date.today()

        med_paracetamol, _ = Medicament.objects.get_or_create(
            nom_commercial="Paracétamol 500mg",
            defaults={
                'denomination_commune': "Paracétamol",
                'categorie': created_cats["Antalgiques & Antipyrétiques"],
                'forme': Medicament.FormePharmaceutique.COMPRIME,
                'dosage': "500 mg",
                'laboratoire': "Laboratoires Génériques",
                'code_barres': "3400930000018",
                'prix_achat_reference': Decimal("1500.00"),
                'prix_vente_standard': Decimal("2200.00"),
                'seuil_alerte': 30
            }
        )

        med_amox, _ = Medicament.objects.get_or_create(
            nom_commercial="Amoxicilline 500mg",
            defaults={
                'denomination_commune': "Amoxicilline trihydratée",
                'categorie': created_cats["Antibiotiques"],
                'forme': Medicament.FormePharmaceutique.GELULE,
                'dosage': "500 mg",
                'laboratoire': "Sandoz / Novartis",
                'code_barres': "3400930000025",
                'prix_achat_reference': Decimal("4500.00"),
                'prix_vente_standard': Decimal("6800.00"),
                'seuil_alerte': 20
            }
        )

        med_vitc, _ = Medicament.objects.get_or_create(
            nom_commercial="Vitamine C 1000mg",
            defaults={
                'denomination_commune': "Acide ascorbique",
                'categorie': created_cats["Vitamines & Compléments"],
                'forme': Medicament.FormePharmaceutique.COMPRIME,
                'dosage': "1000 mg effervescent",
                'laboratoire': "Bayer",
                'code_barres': "3400930000032",
                'prix_achat_reference': Decimal("3000.00"),
                'prix_vente_standard': Decimal("4500.00"),
                'seuil_alerte': 15
            }
        )

        # Création de plusieurs lots pour tester le FEFO sur le Paracétamol :
        # Lot 1 : Expire dans 40 jours (Doit sortir en 1er selon FEFO !)
        # Lot 2 : Expire dans 300 jours (Doit sortir en 2e selon FEFO)
        # Lot 3 : Déjà périmé (Ne doit JAMAIS être vendu !)
        lots_a_creer = [
            (med_paracetamol, "LOT-PARA-PROCHE", today - datetime.timedelta(days=200), today + datetime.timedelta(days=40), 100, 45, Decimal("1450.00")),
            (med_paracetamol, "LOT-PARA-LOINTAIN", today - datetime.timedelta(days=30), today + datetime.timedelta(days=365), 200, 200, Decimal("1500.00")),
            (med_paracetamol, "LOT-PARA-PERIME", today - datetime.timedelta(days=400), today - datetime.timedelta(days=10), 50, 15, Decimal("1400.00")),
            (med_amox, "LOT-AMOX-001", today - datetime.timedelta(days=60), today + datetime.timedelta(days=250), 80, 12, Decimal("4500.00")), # En alerte stock !
            (med_vitc, "LOT-VITC-001", today - datetime.timedelta(days=10), today + datetime.timedelta(days=450), 150, 120, Decimal("3000.00")),
        ]

        for med, num_lot, dt_fab, dt_exp, qte_init, qte_rest, p_achat in lots_a_creer:
            lot, created = LotStock.objects.get_or_create(
                medicament=med,
                numero_lot=num_lot,
                defaults={
                    'fournisseur': salama,
                    'date_fabrication': dt_fab,
                    'date_peremption': dt_exp,
                    'quantite_initiale': qte_init,
                    'quantite_restante': qte_rest,
                    'prix_achat_unitaire': p_achat,
                    'statut': LotStock.StatutLot.ACTIF
                }
            )
            if created:
                # Créer le mouvement de stock d'entrée initial
                MouvementStock.objects.create(
                    lot=lot,
                    type_mouvement=MouvementStock.TypeMouvement.RECEPTION_ACHAT,
                    quantite=qte_init,
                    quantite_avant=0,
                    quantite_apres=qte_init,
                    reference_document="INIT-STOCK-2026",
                    motif="Initialisation du stock de test",
                    auteur=admin_user
                )

        self.stdout.write(self.style.SUCCESS("[OK] Donnees de test initialisees avec succes dans PharmaGest !"))
