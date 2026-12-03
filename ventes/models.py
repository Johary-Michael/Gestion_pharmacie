import uuid
from decimal import Decimal
from django.db import models
from django.core.validators import MinValueValidator
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from partenaires.models import Client
from medicaments.models import Medicament
from stock.models import LotStock
from utilisateurs.models import Utilisateur

def generer_numero_vente():
    today_str = timezone.now().strftime('%Y%m%d')
    suffix = uuid.uuid4().hex[:5].upper()
    return f"VNT-{today_str}-{suffix}"


class Vente(models.Model):
    class ModePaiement(models.TextChoices):
        ESPECES = 'ESPECES', _('Espèces')
        MOBILE_MONEY = 'MOBILE_MONEY', _('Mobile Money (MVola, Orange, Airtel)')
        CARTE_BANCAIRE = 'CARTE_BANCAIRE', _('Carte Bancaire')
        CHEQUE = 'CHEQUE', _('Chèque')
        VIREMENT = 'VIREMENT', _('Virement Bancaire')

    class StatutVente(models.TextChoices):
        VALIDEE = 'VALIDEE', _('Validée / Encaissée')
        ANNULEE = 'ANNULEE', _('Annulée / Remboursée')

    numero_vente = models.CharField(
        max_length=50,
        unique=True,
        default=generer_numero_vente,
        verbose_name=_("N° Ticket de vente")
    )
    client = models.ForeignKey(
        Client,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='achats_effectues',
        verbose_name=_("Client enregistré (optionnel)")
    )
    nom_client_comptoir = models.CharField(
        max_length=150,
        default="Client Comptoir",
        verbose_name=_("Nom du client")
    )
    caissier = models.ForeignKey(
        Utilisateur,
        on_delete=models.PROTECT,
        related_name='ventes_realisees',
        verbose_name=_("Caissier / Opérateur")
    )
    date_vente = models.DateTimeField(default=timezone.now, verbose_name=_("Date & heure de vente"))
    
    montant_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("Montant Total (Ar)")
    )
    montant_recu = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
        verbose_name=_("Montant versé par le client (Ar)")
    )
    monnaie_rendue = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
        verbose_name=_("Monnaie rendue (Ar)")
    )
    
    mode_paiement = models.CharField(
        max_length=30,
        choices=ModePaiement.choices,
        default=ModePaiement.ESPECES,
        verbose_name=_("Mode de règlement")
    )
    reference_paiement = models.CharField(
        max_length=100,
        blank=True,
        verbose_name=_("Réf. transaction / N° Chèque")
    )
    statut = models.CharField(
        max_length=20,
        choices=StatutVente.choices,
        default=StatutVente.VALIDEE,
        verbose_name=_("Statut de la transaction")
    )
    date_enregistrement = models.DateTimeField(auto_now_add=True, verbose_name=_("Date de création"))

    class Meta:
        verbose_name = _("Vente")
        verbose_name_plural = _("Ventes")
        ordering = ['-date_vente']

    def __str__(self):
        return f"{self.numero_vente} - {self.nom_client_comptoir} ({self.montant_total} Ar)"

    @property
    def total_articles(self):
        return sum(ligne.quantite for ligne in self.lignes.all())


class LigneVente(models.Model):
    """RG12 : Conserve le prix et les caractéristiques exactes au moment de la vente."""
    vente = models.ForeignKey(
        Vente,
        on_delete=models.CASCADE,
        related_name='lignes',
        verbose_name=_("Vente")
    )
    medicament = models.ForeignKey(
        Medicament,
        on_delete=models.PROTECT,
        related_name='ventes_lignes',
        verbose_name=_("Médicament")
    )
    lot = models.ForeignKey(
        LotStock,
        on_delete=models.PROTECT,
        related_name='ventes_lot',
        verbose_name=_("Lot délivré (FEFO)")
    )
    quantite = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name=_("Quantité délivrée")
    )
    prix_unitaire = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("Prix unitaire appliqué (Ar)")
    )
    sous_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("Sous-total (Ar)")
    )

    class Meta:
        verbose_name = _("Ligne de vente")
        verbose_name_plural = _("Lignes de vente")

    def __str__(self):
        return f"{self.medicament.nom_commercial} (Lot {self.lot.numero_lot}) x {self.quantite} = {self.sous_total} Ar"

    @property
    def quantite_retournee_totale(self):
        """Quantité totale déjà retournée pour cette ligne de vente."""
        return sum(lr.quantite_retournee for lr in self.retours_lignes.all())

    @property
    def quantite_restante_retournable(self):
        """Quantité qu'il est encore possible de retourner."""
        return max(0, self.quantite - self.quantite_retournee_totale)


def generer_numero_retour():
    today_str = timezone.now().strftime('%Y%m%d')
    suffix = uuid.uuid4().hex[:5].upper()
    return f"RET-{today_str}-{suffix}"


class RetourVente(models.Model):
    """
    Module I & RG11 : Retours produits et annulations avec opérations compensatoires traçables.
    Aucune vente n'est supprimée ; un retour est une transaction officielle opposable.
    """
    class TypeRetour(models.TextChoices):
        ANNULATION_COMPLETE = 'ANNULATION_COMPLETE', _('Annulation totale de la transaction')
        RETOUR_PARTIEL = 'RETOUR_PARTIEL', _('Retour partiel de certains articles')

    numero_retour = models.CharField(
        max_length=50,
        unique=True,
        default=generer_numero_retour,
        verbose_name=_("N° Bon de retour / Avoir")
    )
    vente = models.ForeignKey(
        Vente,
        on_delete=models.PROTECT,
        related_name='retours',
        verbose_name=_("Vente d'origine")
    )
    operateur = models.ForeignKey(
        Utilisateur,
        on_delete=models.PROTECT,
        related_name='retours_enregistres',
        verbose_name=_("Opérateur / Responsable ayant autorisé")
    )
    type_retour = models.CharField(
        max_length=30,
        choices=TypeRetour.choices,
        default=TypeRetour.ANNULATION_COMPLETE,
        verbose_name=_("Type d'opération")
    )
    motif = models.TextField(
        verbose_name=_("Motif obligatoire du retour / annulation"),
        help_text=_("Ex: Erreur de saisie caisse, produit défectueux, ordonnance modifiée, etc.")
    )
    montant_total_rembourse = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("Montant remboursé au client (Ar)")
    )
    mode_remboursement = models.CharField(
        max_length=30,
        choices=Vente.ModePaiement.choices,
        default=Vente.ModePaiement.ESPECES,
        verbose_name=_("Mode de remboursement")
    )
    remis_en_stock = models.BooleanField(
        default=True,
        verbose_name=_("Produit réintégré au stock vendable"),
        help_text=_("Décocher si le médicament est ouvert, abîmé ou non réintégrable au stock actif.")
    )
    date_retour = models.DateTimeField(
        default=timezone.now,
        verbose_name=_("Date et heure du retour")
    )

    class Meta:
        verbose_name = _("Retour / Annulation de vente")
        verbose_name_plural = _("Retours & Annulations de vente")
        ordering = ['-date_retour']

    def __str__(self):
        return f"{self.numero_retour} - Vente {self.vente.numero_vente} ({self.montant_total_rembourse} Ar)"

    @property
    def total_articles_retournes(self):
        return sum(ligne.quantite_retournee for ligne in self.lignes.all())


class LigneRetourVente(models.Model):
    """Ligne individuelle d'un retour, rattachée au lot exact pour traçabilité compensatoire."""
    retour = models.ForeignKey(
        RetourVente,
        on_delete=models.CASCADE,
        related_name='lignes',
        verbose_name=_("Bon de retour")
    )
    ligne_vente = models.ForeignKey(
        LigneVente,
        on_delete=models.PROTECT,
        related_name='retours_lignes',
        verbose_name=_("Ligne de vente d'origine")
    )
    medicament = models.ForeignKey(
        Medicament,
        on_delete=models.PROTECT,
        verbose_name=_("Médicament")
    )
    lot = models.ForeignKey(
        LotStock,
        on_delete=models.PROTECT,
        verbose_name=_("Lot de stock concerné")
    )
    quantite_retournee = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name=_("Quantité retournée")
    )
    prix_unitaire = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("Prix unitaire remboursé (Ar)")
    )
    sous_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("Sous-total remboursé (Ar)")
    )
    remis_en_stock = models.BooleanField(
        default=True,
        verbose_name=_("Remis en stock vendable")
    )

    class Meta:
        verbose_name = _("Ligne de retour")
        verbose_name_plural = _("Lignes de retour")

    def __str__(self):
        return f"{self.medicament.nom_commercial} (Lot {self.lot.numero_lot}) x {self.quantite_retournee}"
