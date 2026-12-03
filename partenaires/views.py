from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import ListView, DetailView, CreateView, UpdateView
from django.contrib import messages
from django.db.models import Q, Count, Sum
from .models import Fournisseur, Client
from .forms import FournisseurForm
from utilisateurs.permissions import (
    RoleRequiredMixin, role_required,
    ROLES_ACHAT_LECTURE, ROLES_ACHAT_ECRITURE
)

class FournisseurListView(RoleRequiredMixin, ListView):
    allowed_roles = ROLES_ACHAT_LECTURE
    model = Fournisseur
    template_name = 'partenaires/fournisseur_list.html'
    context_object_name = 'fournisseurs'
    paginate_by = 10

    def get_queryset(self):
        qs = Fournisseur.objects.annotate(total_commandes=Count('commandes_achat')).all()
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(
                Q(nom_ou_raison_sociale__icontains=q) |
                Q(contact_principal__icontains=q) |
                Q(telephone__icontains=q) |
                Q(numero_fiscal__icontains=q)
            )
        
        statut = self.request.GET.get('statut')
        if statut == 'actif':
            qs = qs.filter(est_actif=True)
        elif statut == 'inactif':
            qs = qs.filter(est_actif=False)
            
        return qs.order_by('nom_ou_raison_sociale')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        all_fourn = Fournisseur.objects.all()
        context['total_fournisseurs'] = all_fourn.count()
        context['total_actifs'] = all_fourn.filter(est_actif=True).count()
        context['total_inactifs'] = all_fourn.filter(est_actif=False).count()
        return context


class FournisseurDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = ROLES_ACHAT_LECTURE
    model = Fournisseur
    template_name = 'partenaires/fournisseur_detail.html'
    context_object_name = 'fournisseur'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        fournisseur = self.object
        # Commandes passées auprès de ce fournisseur
        context['commandes'] = fournisseur.commandes_achat.select_related('cree_par').prefetch_related('lignes').order_by('-date_creation')[:15]
        # Bons de réception effectués
        context['receptions'] = fournisseur.receptions_effectuees.select_related('receptionnaire').order_by('-date_reception')[:10]
        # Lots fournis
        context['lots_fournis'] = fournisseur.lots_fournis.select_related('medicament').order_by('-date_reception')[:15]
        return context


class FournisseurCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = ROLES_ACHAT_ECRITURE
    model = Fournisseur
    form_class = FournisseurForm
    template_name = 'partenaires/fournisseur_form.html'
    success_url = reverse_lazy('partenaires:fournisseur_list')

    def form_valid(self, form):
        messages.success(self.request, f"Le fournisseur '{form.instance.nom_ou_raison_sociale}' a été créé avec succès.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titre_action'] = "Ajouter un nouveau fournisseur"
        return context


class FournisseurUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = ROLES_ACHAT_ECRITURE
    model = Fournisseur
    form_class = FournisseurForm
    template_name = 'partenaires/fournisseur_form.html'

    def get_success_url(self):
        return reverse_lazy('partenaires:fournisseur_detail', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        messages.success(self.request, f"La fiche du fournisseur '{form.instance.nom_ou_raison_sociale}' a été mise à jour.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titre_action'] = f"Modifier : {self.object.nom_ou_raison_sociale}"
        return context


@role_required(*ROLES_ACHAT_ECRITURE)
def fournisseur_toggle_statut(request, pk):
    """Permet d'activer ou désactiver un fournisseur sans compromettre l'historique."""
    fournisseur = get_object_or_404(Fournisseur, pk=pk)
    fournisseur.est_actif = not fournisseur.est_actif
    fournisseur.save()
    etat = "activé" if fournisseur.est_actif else "désactivé"
    messages.info(request, f"Le fournisseur '{fournisseur.nom_ou_raison_sociale}' a été {etat}.")
    return redirect('partenaires:fournisseur_detail', pk=pk)
