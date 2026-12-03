from django import forms
from .models import Fournisseur, Client

class FournisseurForm(forms.ModelForm):
    class Meta:
        model = Fournisseur
        fields = [
            'nom_ou_raison_sociale',
            'contact_principal',
            'telephone',
            'email',
            'numero_fiscal',
            'adresse',
            'est_actif'
        ]
        widgets = {
            'nom_ou_raison_sociale': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: Salama Madagascar, Sanofi...'}),
            'contact_principal': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nom du délégué ou commercial'}),
            'telephone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ex: 034 00 000 00'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'contact@fournisseur.mg'}),
            'numero_fiscal': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'NIF / STAT / Réf fiscale'}),
            'adresse': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'placeholder': 'Adresse géographique ou postale'}),
            'est_actif': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
