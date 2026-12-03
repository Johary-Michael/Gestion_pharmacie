from django.db import models
from django.db.models import Q, CheckConstraint
from django.core.validators import MinValueValidator
from django.utils.translation import gettext_lazy as _
from decimal import Decimal
from datetime import date

from medicaments.models import Medicament
from partenaires.models import Fournisseur
from utilisateurs.models import Utilisateur


class LotStock(models.Model):
    class StatutLot(models.TextChoices):
        ACTIF = 'ACTIF', _('Actif / En stock')
        BLOQUE = 'BLOQUE', _('Bloqué / En quarantaine')
        EPUISE = 'EPUISE', _('Épuisé')
        DETRUIT = 'DETRUIT', _('Détruit / Mis au rebut')

    medicament = models.ForeignKey(
        Medicament,
        on_delete=models.PROTECT,
        related_name='lots',
        verbose_name=_("Médicament")
    )
    numero_lot = models.CharField(max_length=100, db_index=True, verbose_name=_("Numéro de lot"))
    fournisseur = models.ForeignKey(
        Fournisseur,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='lots_fournis',
        verbose_name=_("Fournisseur d'origine")
    )
    date_fabrication = models.DateField(blank=True, null=True, verbose_name=_("Date de fabrication"))
    date_peremption = models.DateField(db_index=True, verbose_name=_("Date de péremption"))
    
    quantite_initiale = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name=_("Quantité reçue initialement")
    )
    quantite_restante = models.PositiveIntegerField(
        default=0,
        verbose_name=_("Quantité restante en stock")
    )
    prix_achat_unitaire = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("Prix d'achat unitaire réel de ce lot")
    )
    statut = models.CharField(
        max_length=20,
        choices=StatutLot.choices,
        default=StatutLot.ACTIF,
        verbose_name=_("Statut du lot")
    )
    date_reception = models.DateTimeField(auto_now_add=True, verbose_name=_("Date de réception"))

    class Meta:
        verbose_name = _("Lot de stock")
        verbose_name_plural = _("Lots de stock")
        constraints = [
            # RG07 : Empêche formellement le stock négatif au niveau SQL
            CheckConstraint(
                condition=Q(quantite_restante__gte=0),
                name='quantite_restante_non_negative'
            ),
            # Empêche un même numéro de lot pour un même médicament
            models.UniqueConstraint(
                fields=['medicament', 'numero_lot'],
                name='unique_lot_par_medicament'
            )
        ]
        ordering = ['date_peremption', 'date_reception']

    def __str__(self):
        return f"{self.medicament.nom_commercial} | Lot {self.numero_lot} (Exp: {self.date_peremption:%d/%m/%Y}) - Qte: {self.quantite_restante}"

    @property
    def est_perime(self):
        """Vérifie si la date du jour a dépassé la date de péremption."""
        return self.date_peremption < date.today()

    @property
    def jours_avant_peremption(self):
        return (self.date_peremption - date.today()).days

    @property
    def est_proche_peremption(self):
        """Alerte pour les produits dont la péremption approche (90 jours)."""
        delta = self.jours_avant_peremption
        return 0 <= delta <= 90

    @property
    def est_disponible_vente(self):
        """RG08 : Un lot périmé, épuisé ou bloqué ne peut être vendu."""
        return (
            self.statut == self.StatutLot.ACTIF and
            self.quantite_restante > 0 and
            not self.est_perime
        )

    @classmethod
    def get_lots_disponibles_fefo(cls, medicament):
        """
        Règle FEFO (First Expired, First Out) :
        Retourne les lots vendables ordonnés par date de péremption la plus proche.
        """
        return cls.objects.filter(
            medicament=medicament,
            statut=cls.StatutLot.ACTIF,
            quantite_restante__gt=0,
            date_peremption__gte=date.today()
        ).order_by('date_peremption', 'date_reception')


class MouvementStock(models.Model):
    """RG06, RG09 : Traçabilité immuable de chaque entrée / sortie / correction."""
    class TypeMouvement(models.TextChoices):
        RECEPTION_ACHAT = 'ENTREE_ACHAT', _('Entrée : Réception d’achat')
        SORTIE_VENTE = 'SORTIE_VENTE', _('Sortie : Vente comptoir')
        RETOUR_CLIENT = 'RETOUR_CLIENT', _('Entrée : Retour client réintégré')
        RETOUR_FOURNISSEUR = 'RETOUR_FOURNISSEUR', _('Sortie : Retour fournisseur')
        PEREMPTION = 'PEREMPTION', _('Sortie : Retrait produit périmé')
        CASSE_PERTE = 'CASSE_PERTE', _('Sortie : Casse ou perte')
        AJUSTEMENT_INVENTAIRE = 'AJUSTEMENT', _('Correction : Inventaire physique')

    lot = models.ForeignKey(
        LotStock,
        on_delete=models.PROTECT,
        related_name='mouvements',
        verbose_name=_("Lot concerné")
    )
    type_mouvement = models.CharField(
        max_length=30,
        choices=TypeMouvement.choices,
        verbose_name=_("Type de mouvement")
    )
    quantite = models.IntegerField(
        verbose_name=_("Quantité déplacée"),
        help_text=_("Positive pour une entrée, négative pour une sortie.")
    )
    quantite_avant = models.PositiveIntegerField(verbose_name=_("Quantité avant mouvement"))
    quantite_apres = models.PositiveIntegerField(verbose_name=_("Quantité après mouvement"))
    
    reference_document = models.CharField(
        max_length=100,
        blank=True,
        verbose_name=_("N° Pièce justificative"),
        help_text=_("Ex: N° Ticket de vente, N° Bon de réception, Réf. inventaire.")
    )
    motif = models.CharField(max_length=255, blank=True, verbose_name=_("Motif / Commentaire"))
    auteur = models.ForeignKey(
        Utilisateur,
        on_delete=models.PROTECT,
        related_name='mouvements_stock_effectues',
        verbose_name=_("Auteur de l'opération")
    )
    date_mouvement = models.DateTimeField(auto_now_add=True, verbose_name=_("Date et heure"))

    class Meta:
        verbose_name = _("Mouvement de stock")
        verbose_name_plural = _("Mouvements de stock")
        ordering = ['-date_mouvement']

    def __str__(self):
        signe = "+" if self.quantite > 0 else ""
        return f"{self.date_mouvement:%d/%m/%Y %H:%M} | {self.lot.medicament.nom_commercial} ({self.lot.numero_lot}) : {signe}{self.quantite} ({self.get_type_mouvement_display()})"
