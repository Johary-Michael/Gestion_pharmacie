from django import forms
from django.utils.translation import gettext_lazy as _
from .models import RetourVente, Vente


class RetourVenteForm(forms.ModelForm):
    """Formulaire de saisie d'un retour client ou d'une annulation de vente (Module I)."""
    class Meta:
        model = RetourVente
        fields = ['type_retour', 'motif', 'mode_remboursement', 'remis_en_stock']
        widgets = {
            'type_retour': forms.Select(attrs={'class': 'form-select', 'id': 'id_type_retour'}),
            'motif': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 3,
                'placeholder': _("Précisez obligatoirement le motif du retour ou de l'annulation (ex: Erreur de produit, boîte endommagée, prescription annulée...)"),
                'required': True
            }),
            'mode_remboursement': forms.Select(attrs={'class': 'form-select'}),
            'remis_en_stock': forms.CheckboxInput(attrs={'class': 'form-check-input', 'id': 'id_remis_en_stock'}),
        }
        labels = {
            'type_retour': _("Type d'opération"),
            'motif': _("Motif de l'opération (Obligatoire)"),
            'mode_remboursement': _("Mode de remboursement"),
            'remis_en_stock': _("Réintégrer ces quantités dans le stock actif"),
        }
        help_texts = {
            'remis_en_stock': _("Cocher si le médicament est scellé, intact et réutilisable. Décocher s'il est périmé, ouvert ou abîmé."),
        }
