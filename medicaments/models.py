from django.db import models
from django.core.validators import MinValueValidator
from django.utils.translation import gettext_lazy as _
from decimal import Decimal

class Categorie(models.Model):
    nom = models.CharField(max_length=150, unique=True, verbose_name=_("Nom de la catégorie"))
    description = models.TextField(blank=True, verbose_name=_("Description"))
    date_creation = models.DateTimeField(auto_now_add=True, verbose_name=_("Date de création"))

    class Meta:
        verbose_name = _("Catégorie")
        verbose_name_plural = _("Catégories")
        ordering = ['nom']

    def __str__(self):
        return self.nom


class Medicament(models.Model):
    class FormePharmaceutique(models.TextChoices):
        COMPRIME = 'COMPRIME', _('Comprimé')
        GELULE = 'GELULE', _('Gélule')
        SIROP = 'SIROP', _('Sirop / Suspension')
        INJECTABLE = 'INJECTABLE', _('Solution injectable')
        POMMADE = 'POMMADE', _('Pommade / Crème')
        GOUTTES = 'GOUTTES', _('Gouttes')
        SUPPOSITOIRE = 'SUPPOSITOIRE', _('Suppositoire')
        AUTRE = 'AUTRE', _('Autre')

    class StatutMedicament(models.TextChoices):
        ACTIF = 'ACTIF', _('Actif')
        ARCHIVE = 'ARCHIVE', _('Archivé')

    nom_commercial = models.CharField(max_length=200, db_index=True, verbose_name=_("Nom commercial"))
    denomination_commune = models.CharField(
        max_length=200,
        blank=True,
        verbose_name=_("DCI (Dénomination Commune Internationale)")
    )
    categorie = models.ForeignKey(
        Categorie,
        on_delete=models.PROTECT,  # Empêche la suppression d'une catégorie liée à un médicament
        related_name='medicaments',
        verbose_name=_("Catégorie")
    )
    forme = models.CharField(
        max_length=30,
        choices=FormePharmaceutique.choices,
        default=FormePharmaceutique.COMPRIME,
        verbose_name=_("Forme pharmaceutique")
    )
    dosage = models.CharField(max_length=100, blank=True, verbose_name=_("Dosage (ex: 500 mg, 1g)"))
    laboratoire = models.CharField(max_length=150, blank=True, verbose_name=_("Fabricant / Laboratoire"))
    
    # RG02 : Code-barres unique si renseigné
    code_barres = models.CharField(
        max_length=100,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
        verbose_name=_("Code-barres")
    )
    photo = models.ImageField(upload_to='medicaments/', blank=True, null=True, verbose_name=_("Photo"))

    # RG03 : Prix et seuils strictement positifs ou nuls
    prix_achat_reference = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("Prix d'achat unitaire de référence")
    )
    prix_vente_standard = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        verbose_name=_("Prix de vente standard")
    )
    seuil_alerte = models.PositiveIntegerField(
        default=10,
        verbose_name=_("Seuil d'alerte de stock"),
        help_text=_("Déclenche une notification lorsque le stock disponible global passe sous ce seuil.")
    )
    statut = models.CharField(
        max_length=20,
        choices=StatutMedicament.choices,
        default=StatutMedicament.ACTIF,
        verbose_name=_("Statut")
    )
    date_creation = models.DateTimeField(auto_now_add=True, verbose_name=_("Date de création"))
    date_modification = models.DateTimeField(auto_now=True, verbose_name=_("Dernière modification"))

    class Meta:
        verbose_name = _("Médicament")
        verbose_name_plural = _("Médicaments")
        ordering = ['nom_commercial']

    def __str__(self):
        dosage_info = f" {self.dosage}" if self.dosage else ""
        return f"{self.nom_commercial}{dosage_info} - {self.get_forme_display()}"

    @property
    def stock_total_disponible(self):
        """Calcule le stock total disponible uniquement sur les lots valides et non bloqués."""
        lots_valides = self.lots.filter(statut='ACTIF', quantite_restante__gt=0)
        return sum(lot.quantite_restante for lot in lots_valides if not lot.est_perime)

    @property
    def est_en_alerte_stock(self):
        return self.stock_total_disponible <= self.seuil_alerte
