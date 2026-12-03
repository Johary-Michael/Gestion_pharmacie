from django.db import models
from django.utils.translation import gettext_lazy as _

class Fournisseur(models.Model):
    nom_ou_raison_sociale = models.CharField(max_length=200, unique=True, verbose_name=_("Nom ou Raison sociale"))
    contact_principal = models.CharField(max_length=150, blank=True, verbose_name=_("Nom du contact"))
    telephone = models.CharField(max_length=50, verbose_name=_("Téléphone"))
    email = models.EmailField(blank=True, null=True, verbose_name=_("Adresse e-mail"))
    adresse = models.TextField(blank=True, verbose_name=_("Adresse physique"))
    numero_fiscal = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name=_("NIF / STAT / Identifiant professionnel")
    )
    est_actif = models.BooleanField(
        default=True,
        verbose_name=_("Actif"),
        help_text=_("Désactiver pour suspendre les commandes sans supprimer l'historique comptable.")
    )
    date_creation = models.DateTimeField(auto_now_add=True, verbose_name=_("Date de création"))

    class Meta:
        verbose_name = _("Fournisseur")
        verbose_name_plural = _("Fournisseurs")
        ordering = ['nom_ou_raison_sociale']

    def __str__(self):
        return self.nom_ou_raison_sociale


class Client(models.Model):
    """Module E : Clients identifiés ou fidélisés (les ventes comptoir utilisent un profil par défaut)"""
    nom = models.CharField(max_length=150, verbose_name=_("Nom complet / Raison sociale"))
    telephone = models.CharField(max_length=50, blank=True, null=True, verbose_name=_("Téléphone"))
    email = models.EmailField(blank=True, null=True, verbose_name=_("Adresse e-mail"))
    adresse = models.TextField(blank=True, verbose_name=_("Adresse"))
    est_actif = models.BooleanField(default=True, verbose_name=_("Actif"))
    date_creation = models.DateTimeField(auto_now_add=True, verbose_name=_("Date d'enregistrement"))

    class Meta:
        verbose_name = _("Client")
        verbose_name_plural = _("Clients")
        ordering = ['nom']

    def __str__(self):
        return self.nom
