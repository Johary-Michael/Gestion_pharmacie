from django import forms
from django.core.exceptions import ValidationError
from decimal import Decimal
from .models import Medicament, Categorie

class MedicamentForm(forms.ModelForm):
    class Meta:
        model = Medicament
        fields = [
            'nom_commercial',
            'denomination_commune',
            'categorie',
            'forme',
            'dosage',
            'laboratoire',
            'code_barres',
            'photo',
            'prix_achat_reference',
            'prix_vente_standard',
            'seuil_alerte',
            'statut'
        ]
        widgets = {
            'nom_commercial': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Paracétamol Biogaran'}),
            'denomination_commune': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Paracétamol'}),
            'categorie': forms.Select(attrs={'class': 'form-select'}),
            'forme': forms.Select(attrs={'class': 'form-select'}),
            'dosage': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: 500 mg ou 100 ml'}),
            'laboratoire': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Sanofi, Sandoz...'}),
            'code_barres': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Code EAN-13 ou interne'}),
            'photo': forms.FileInput(attrs={'class': 'form-control'}),
            'prix_achat_reference': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'prix_vente_standard': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01', 'min': '0'}),
            'seuil_alerte': forms.NumberInput(attrs={'class': 'form-control', 'min': '0'}),
            'statut': forms.Select(attrs={'class': 'form-select'}),
        }

    def clean_prix_achat_reference(self):
        prix = self.cleaned_data.get('prix_achat_reference')
        if prix is not None and prix < Decimal('0.00'):
            raise ValidationError("Le prix d'achat ne peut pas être négatif.")
        return prix

    def clean_prix_vente_standard(self):
        prix_vente = self.cleaned_data.get('prix_vente_standard')
        if prix_vente is not None and prix_vente < Decimal('0.00'):
            raise ValidationError("Le prix de vente ne peut pas être négatif.")
        return prix_vente

    def clean_code_barres(self):
        cb = self.cleaned_data.get('code_barres')
        if cb:
            cb = cb.strip()
            # RG02 : Vérifier l'unicité du code-barres s'il est renseigné
            qs = Medicament.objects.filter(code_barres=cb)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise ValidationError("Ce code-barres est déjà attribué à un autre médicament.")
        return cb or None


class CategorieForm(forms.ModelForm):
    class Meta:
        model = Categorie
        fields = ['nom', 'description']
        widgets = {
            'nom': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Antibiotiques, Antalgiques...'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Description de la classe thérapeutique...'}),
        }

    def clean_nom(self):
        nom = self.cleaned_data.get('nom')
        if nom:
            nom = nom.strip()
            qs = Categorie.objects.filter(nom__iexact=nom)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise ValidationError("Une catégorie portant ce nom existe déjà.")
        return nom
