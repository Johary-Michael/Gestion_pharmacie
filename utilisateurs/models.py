from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils.translation import gettext_lazy as _

class Utilisateur(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = 'ADMIN', _('Administrateur')
        PHARMACIEN = 'PHARMACIEN', _('Pharmacien Responsable')
        GESTIONNAIRE_STOCK = 'GESTIONNAIRE_STOCK', _('Gestionnaire de Stock')
        CAISSIER = 'CAISSIER', _('Caissier')
        RESPONSABLE_GESTION = 'RESPONSABLE_GESTION', _('Responsable de Gestion')

    role = models.CharField(
        max_length=30,
        choices=Role.choices,
        default=Role.CAISSIER,
        verbose_name=_("Rôle"),
        help_text=_("Définit les permissions métier de l'utilisateur.")
    )
    telephone = models.CharField(max_length=20, blank=True, null=True, verbose_name=_("Téléphone"))
    est_actif_metier = models.BooleanField(
        default=True,
        verbose_name=_("Compte actif"),
        help_text=_("Permet de désactiver un compte sans rompre l'historique d'audit.")
    )

    class Meta:
        verbose_name = _("Utilisateur")
        verbose_name_plural = _("Utilisateurs")

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"


class JournalAudit(models.Model):
    """RG09 : Enregistrement de l'auteur et de la date des opérations sensibles"""
    class Action(models.TextChoices):
        CREATION = 'CREATION', _('Création')
        MODIFICATION = 'MODIFICATION', _('Modification')
        SUPPRESSION = 'SUPPRESSION', _('Suppression')
        VALIDATION_VENTE = 'VALIDATION_VENTE', _('Validation de vente')
        RECEPTION_ACHAT = 'RECEPTION_ACHAT', _('Réception d’achat')
        AJUSTEMENT_STOCK = 'AJUSTEMENT_STOCK', _('Ajustement de stock')
        RETOUR_PRODUIT = 'RETOUR_PRODUIT', _('Retour produit')

    utilisateur = models.ForeignKey(
        Utilisateur,
        on_delete=models.SET_NULL,
        null=True,
        related_name='actions_audit',
        verbose_name=_("Utilisateur")
    )
    action = models.CharField(max_length=50, choices=Action.choices, verbose_name=_("Action"))
    entite = models.CharField(max_length=100, verbose_name=_("Entité ciblée"))
    entite_id = models.CharField(max_length=100, verbose_name=_("ID Entité"), blank=True)
    description = models.TextField(verbose_name=_("Détail de l'opération"))
    adresse_ip = models.GenericIPAddressField(null=True, blank=True, verbose_name=_("Adresse IP"))
    date_action = models.DateTimeField(auto_now_add=True, verbose_name=_("Date et heure"))

    class Meta:
        verbose_name = _("Journal d'audit")
        verbose_name_plural = _("Journaux d'audit")
        ordering = ['-date_action']

    def __str__(self):
        return f"[{self.date_action:%d/%m/%Y %H:%M}] {self.utilisateur} - {self.action} on {self.entite}"
