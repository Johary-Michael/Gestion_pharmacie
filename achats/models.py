import uuid
from decimal import Decimal
from datetime import date
from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from partenaires.models import Fournisseur
from medicaments.models import Medicament
from stock.models import LotStock
from utilisateurs.models import Utilisateur

def generer_numero_commande():
    today_str = timezone.now().strftime('%Y%m%d')
    suffix = uuid.uuid4().hex[:5].upper()
    return f"CMD-{today_str}-{suffix}"

def generer_numero_reception():
    today_str = timezone.now().strftime('%Y%m%d')
    suffix = uuid.uuid4().hex[:5].upper()
    return f"REC-{today_str}-{suffix}"


class CommandeAchat(models.Model):
    class StatutCommande(models.TextChoices):
        BROUILLON = 'BROUILLON', _('Brouillon')
        COMMANDEE = 'COMMANDEE', _('Commandée / Validée')
        PARTIELLEMENT_RECUE = 'PARTIELLEMENT_RECUE', _('Partiellement réceptionnée')
        ENTIEREMENT_RECUE = 'ENTIEREMENT_RECUE', _('Entièrement réceptionnée')
        ANNULEE = 'ANNULEE', _('Annulée')

    numero_commande = models.CharField(
        max_length=50,
        unique=True,
        default=generer_numero_commande,
        verbose_name=_("N° de commande")
    )
    fournisseur = models.ForeignKey(
        Fournisseur,
        on_delete=models.PROTECT,
        related_name='commandes_achat',
        verbose_name=_("Fournisseur")
    )
    statut = models.CharField(
        max_length=30,
        choices=StatutCommande.choices,
        default=StatutCommande.BROUILLON,
        verbose_name=_("Statut")
    )
    date_commande = models.DateField(default=date.today, verbose_name=_("Date de commande"))
    cree_par = models.ForeignKey(
        Utilisateur,
        on_delete=models.PROTECT,
        related_name='commandes_creees',
        verbose_name=_("Créé par")
    )
    notes = models.TextField(blank=True, verbose_name=_("Notes / Remarques"))
    date_creation = models.DateTimeField(auto_now_add=True, verbose_name=_("Date de création"))
    date_modification = models.DateTimeField(auto_now=True, verbose_name=_("Dernière modification"))

    class Meta:
        verbose_name = _("Commande d'achat")
        verbose_name_plural = _("Commandes d'achat")
        ordering = ['-date_creation']

    def __str__(self):
        return f"{self.numero_commande} - {self.fournisseur.nom_ou_raison_sociale} ({self.get_statut_display()})"

    @property
    def montant_total(self):
        return sum(ligne.sous_total for ligne in self.lignes.all())

    @property
    def total_quantite_commandee(self):
        return sum(ligne.quantite_commandee for ligne in self.lignes.all())

    @property
    def total_quantite_recue(self):
        return sum(ligne.quantite_recue for ligne in self.lignes.all())

    @property
    def progression_reception_pct(self):
        tot_cmd = self.total_quantite_commandee
        if tot_cmd <= 0:
            return 0
        return min(100, int((self.total_quantite_recue / tot_cmd) * 100))

    def recalculer_statut_reception(self):
        """Met à jour automatiquement le statut selon les quantités reçues."""
        if self.statut == self.StatutCommande.ANNULEE:
            return
        total_cmd = self.total_quantite_commandee
        total_rec = self.total_quantite_recue
        if total_rec == 0:
            if self.statut != self.StatutCommande.BROUILLON:
                self.statut = self.StatutCommande.COMMANDEE
        elif total_rec >= total_cmd:
            self.statut = self.StatutCommande.ENTIEREMENT_RECUE
        else:
            self.statut = self.StatutCommande.PARTIELLEMENT_RECUE
        self.save()


class LigneCommandeAchat(models.Model):
    commande = models.ForeignKey(
        CommandeAchat,
        on_delete=models.CASCADE,
        related_name='lignes',
        verbose_name=_("Commande")
    )
    medicament = models.ForeignKey(
        Medicament,
        on_delete=models.PROTECT,
        related_name='lignes_commande_achat',
        verbose_name=_("Médicament")
    )
    quantite_commandee = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name=_("Quantité commandée")
    )
    quantite_recue = models.PositiveIntegerField(
        default=0,
        verbose_name=_("Quantité déjà reçue")
    )
    prix_achat_unitaire = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("Prix d'achat unitaire (Ar)")
    )

    class Meta:
        verbose_name = _("Ligne de commande d'achat")
        verbose_name_plural = _("Lignes de commande d'achat")
        unique_together = ('commande', 'medicament')

    def __str__(self):
        return f"{self.medicament.nom_commercial} x {self.quantite_commandee}"

    @property
    def sous_total(self):
        return self.quantite_commandee * self.prix_achat_unitaire

    @property
    def reste_a_recevoir(self):
        return max(0, self.quantite_commandee - self.quantite_recue)

    @property
    def est_completement_recue(self):
        return self.quantite_recue >= self.quantite_commandee


class ReceptionAchat(models.Model):
    """RG05 : Une réception validée augmente le stock une seule fois avec traçabilité."""
    numero_reception = models.CharField(
        max_length=50,
        unique=True,
        default=generer_numero_reception,
        verbose_name=_("N° Bon de réception")
    )
    commande = models.ForeignKey(
        CommandeAchat,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='receptions',
        verbose_name=_("Commande d'origine (facultatif)")
    )
    fournisseur = models.ForeignKey(
        Fournisseur,
        on_delete=models.PROTECT,
        related_name='receptions_effectuees',
        verbose_name=_("Fournisseur")
    )
    date_reception = models.DateTimeField(default=timezone.now, verbose_name=_("Date & heure de réception"))
    numero_bl_fournisseur = models.CharField(
        max_length=100,
        blank=True,
        verbose_name=_("N° Bon de livraison (BL) fournisseur")
    )
    receptionnaire = models.ForeignKey(
        Utilisateur,
        on_delete=models.PROTECT,
        related_name='receptions_enregistrees',
        verbose_name=_("Réceptionné par")
    )
    remarques = models.TextField(blank=True, verbose_name=_("Remarques"))
    date_enregistrement = models.DateTimeField(auto_now_add=True, verbose_name=_("Date d'enregistrement"))

    class Meta:
        verbose_name = _("Bon de réception")
        verbose_name_plural = _("Bons de réception")
        ordering = ['-date_reception']

    def __str__(self):
        return f"{self.numero_reception} - {self.fournisseur.nom_ou_raison_sociale} ({self.date_reception:%d/%m/%Y})"

    @property
    def montant_total(self):
        return sum(ligne.sous_total for ligne in self.lignes.all())

    @property
    def total_quantite(self):
        return sum(ligne.quantite_recue for ligne in self.lignes.all())


class LigneReceptionAchat(models.Model):
    reception = models.ForeignKey(
        ReceptionAchat,
        on_delete=models.CASCADE,
        related_name='lignes',
        verbose_name=_("Bon de réception")
    )
    ligne_commande = models.ForeignKey(
        LigneCommandeAchat,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lignes_reception',
        verbose_name=_("Ligne de commande associée")
    )
    medicament = models.ForeignKey(
        Medicament,
        on_delete=models.PROTECT,
        related_name='lignes_reception_achat',
        verbose_name=_("Médicament")
    )
    numero_lot = models.CharField(max_length=100, verbose_name=_("N° de Lot"))
    date_fabrication = models.DateField(blank=True, null=True, verbose_name=_("Date de fabrication"))
    date_peremption = models.DateField(verbose_name=_("Date de péremption"))
    quantite_recue = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name=_("Quantité reçue")
    )
    prix_achat_unitaire = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("Prix d'achat unitaire réel")
    )
    lot_stock = models.ForeignKey(
        LotStock,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lignes_reception_associees',
        verbose_name=_("Lot de stock créé/alimenté")
    )

    class Meta:
        verbose_name = _("Ligne de réception")
        verbose_name_plural = _("Lignes de réception")

    def __str__(self):
        return f"{self.medicament.nom_commercial} (Lot: {self.numero_lot}) x {self.quantite_recue}"

    @property
    def sous_total(self):
        return self.quantite_recue * self.prix_achat_unitaire
