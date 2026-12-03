from django import forms
from django.forms import inlineformset_factory
from .models import CommandeAchat, LigneCommandeAchat, ReceptionAchat, LigneReceptionAchat
from partenaires.models import Fournisseur
from medicaments.models import Medicament

class CommandeAchatForm(forms.ModelForm):
    class Meta:
        model = CommandeAchat
        fields = ['fournisseur', 'date_commande', 'notes']
        widgets = {
            'fournisseur': forms.Select(attrs={'class': 'form-select'}),
            'date_commande': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'notes': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Notes ou conditions particulières...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # N'autoriser que les fournisseurs actifs pour de nouvelles commandes
        self.fields['fournisseur'].queryset = Fournisseur.objects.filter(est_actif=True).order_by('nom_ou_raison_sociale')


class LigneCommandeAchatForm(forms.ModelForm):
    class Meta:
        model = LigneCommandeAchat
        fields = ['medicament', 'quantite_commandee', 'prix_achat_unitaire']
        widgets = {
            'medicament': forms.Select(attrs={'class': 'form-select medicament-select'}),
            'quantite_commandee': forms.NumberInput(attrs={'class': 'form-control qte-input', 'min': '1'}),
            'prix_achat_unitaire': forms.NumberInput(attrs={'class': 'form-control prix-input', 'step': '0.01', 'min': '0'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['medicament'].queryset = Medicament.objects.filter(
            statut=Medicament.StatutMedicament.ACTIF
        ).order_by('nom_commercial')


LigneCommandeFormSet = inlineformset_factory(
    CommandeAchat,
    LigneCommandeAchat,
    form=LigneCommandeAchatForm,
    extra=1,
    can_delete=True
)


class ReceptionAchatForm(forms.ModelForm):
    class Meta:
        model = ReceptionAchat
        fields = ['numero_bl_fournisseur', 'remarques']
        widgets = {
            'numero_bl_fournisseur': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: BL-2026-9874'}),
            'remarques': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Observations à la livraison (état des colis, conformité...)'}),
        }

