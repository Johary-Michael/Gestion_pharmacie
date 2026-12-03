from django.shortcuts import render, get_object_or_404, redirect
from django.urls import reverse_lazy
from django.views.generic import ListView, DetailView, CreateView, UpdateView, DeleteView
from django.contrib import messages
from django.db.models import Q, Count
from django.db.models.deletion import ProtectedError
from .models import Medicament, Categorie
from .forms import MedicamentForm, CategorieForm
from utilisateurs.permissions import RoleRequiredMixin, ROLES_CATALOGUE_LECTURE, ROLES_CATALOGUE_ECRITURE

class MedicamentListView(RoleRequiredMixin, ListView):
    allowed_roles = ROLES_CATALOGUE_LECTURE
    model = Medicament
    template_name = 'medicaments/medicament_list.html'
    context_object_name = 'medicaments'
    paginate_by = 10

    def get_queryset(self):
        qs = Medicament.objects.select_related('categorie').prefetch_related('lots').all()
        
        # Recherche textuelle (nom, dci, code-barres, laboratoire)
        search_query = self.request.GET.get('q', '').strip()
        if search_query:
            qs = qs.filter(
                Q(nom_commercial__icontains=search_query) |
                Q(denomination_commune__icontains=search_query) |
                Q(code_barres__icontains=search_query) |
                Q(laboratoire__icontains=search_query)
            )

        # Filtre par catégorie
        categorie_id = self.request.GET.get('categorie')
        if categorie_id:
            qs = qs.filter(categorie_id=categorie_id)

        # Filtre par forme
        forme = self.request.GET.get('forme')
        if forme:
            qs = qs.filter(forme=forme)

        # Filtre par statut
        statut = self.request.GET.get('statut')
        if statut:
            qs = qs.filter(statut=statut)
        else:
            # Par défaut, n'afficher que les actifs sauf si demandé
            statut_filtre = self.request.GET.get('voir_archives')
            if not statut_filtre:
                qs = qs.filter(statut=Medicament.StatutMedicament.ACTIF)

        # Tri
        tri = self.request.GET.get('tri', 'nom_commercial')
        if tri in ['nom_commercial', '-nom_commercial', 'prix_vente_standard', '-prix_vente_standard', 'date_creation', '-date_creation']:
            qs = qs.order_by(tri)

        # Filtre par niveau de stock
        filtre_stock = self.request.GET.get('stock')
        if filtre_stock:
            medicaments_list = list(qs)
            if filtre_stock == 'rupture':
                pks = [m.pk for m in medicaments_list if m.stock_total_disponible <= 0]
                qs = qs.filter(pk__in=pks)
            elif filtre_stock == 'alerte':
                pks = [m.pk for m in medicaments_list if 0 < m.stock_total_disponible <= m.seuil_alerte]
                qs = qs.filter(pk__in=pks)
            elif filtre_stock == 'ok':
                pks = [m.pk for m in medicaments_list if m.stock_total_disponible > m.seuil_alerte]
                qs = qs.filter(pk__in=pks)

        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        all_meds = list(Medicament.objects.prefetch_related('lots').filter(statut=Medicament.StatutMedicament.ACTIF))
        context['categories'] = Categorie.objects.all().order_by('nom')
        context['formes'] = Medicament.FormePharmaceutique.choices
        context['total_actifs'] = len(all_meds)
        context['total_rupture'] = sum(1 for m in all_meds if m.stock_total_disponible <= 0)
        context['total_alerte'] = sum(1 for m in all_meds if 0 < m.stock_total_disponible <= m.seuil_alerte)
        
        # Conserver les paramètres GET pour la pagination
        get_params = self.request.GET.copy()
        if 'page' in get_params:
            del get_params['page']
        context['params_url'] = get_params.urlencode()
        return context


class MedicamentDetailView(RoleRequiredMixin, DetailView):
    allowed_roles = ROLES_CATALOGUE_LECTURE
    model = Medicament
    template_name = 'medicaments/medicament_detail.html'
    context_object_name = 'medicament'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        med = self.object
        # Récupération des lots classés selon la méthode FEFO
        context['lots_fefo'] = med.lots.all().order_by('date_peremption', 'date_reception')
        # Historique des mouvements de stock
        from stock.models import MouvementStock
        context['derniers_mouvements'] = MouvementStock.objects.filter(
            lot__medicament=med
        ).select_related('lot', 'auteur').order_by('-date_mouvement')[:10]
        return context


class MedicamentCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = ROLES_CATALOGUE_ECRITURE
    model = Medicament
    form_class = MedicamentForm
    template_name = 'medicaments/medicament_form.html'
    success_url = reverse_lazy('medicaments:medicament_list')

    def form_valid(self, form):
        messages.success(self.request, f"Le médicament '{form.instance.nom_commercial}' a été enregistré avec succès.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titre_action'] = "Ajouter un nouveau médicament"
        context['btn_texte'] = "Enregistrer le médicament"
        return context


class MedicamentUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = ROLES_CATALOGUE_ECRITURE
    model = Medicament
    form_class = MedicamentForm
    template_name = 'medicaments/medicament_form.html'

    def get_success_url(self):
        return reverse_lazy('medicaments:medicament_detail', kwargs={'pk': self.object.pk})

    def form_valid(self, form):
        messages.success(self.request, f"Les informations du médicament '{form.instance.nom_commercial}' ont été mises à jour.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titre_action'] = f"Modifier : {self.object.nom_commercial}"
        context['btn_texte'] = "Mettre à jour"
        return context


class MedicamentDeleteOrArchiveView(RoleRequiredMixin, DeleteView):
    allowed_roles = ROLES_CATALOGUE_ECRITURE
    model = Medicament
    template_name = 'medicaments/medicament_confirm_delete.html'
    success_url = reverse_lazy('medicaments:medicament_list')

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        action = request.POST.get('action_type', 'supprimer')
        
        # Si des lots ou mouvements existent, la suppression est bloquée (RG10) -> proposer l'archivage
        has_lots = self.object.lots.exists()

        if action == 'archiver' or (action == 'supprimer' and has_lots):
            self.object.statut = Medicament.StatutMedicament.ARCHIVE
            self.object.save()
            messages.warning(
                request,
                f"Le médicament '{self.object.nom_commercial}' ne peut être supprimé car des lots/historiques existent. Il a été archivé (RG10)."
            )
            return redirect(self.success_url)

        try:
            nom = self.object.nom_commercial
            self.object.delete()
            messages.success(request, f"Le médicament '{nom}' a été définitivement supprimé.")
            return redirect(self.success_url)
        except ProtectedError:
            self.object.statut = Medicament.StatutMedicament.ARCHIVE
            self.object.save()
            messages.warning(
                request,
                f"Suppression impossible en raison de liaisons de données. Le médicament '{self.object.nom_commercial}' a été archivé."
            )
            return redirect(self.success_url)


# ==========================================
# GESTION DES CATÉGORIES (MODULE C)
# ==========================================

class CategorieListView(RoleRequiredMixin, ListView):
    allowed_roles = ROLES_CATALOGUE_LECTURE
    model = Categorie
    template_name = 'medicaments/categorie_list.html'
    context_object_name = 'categories'

    def get_queryset(self):
        qs = Categorie.objects.annotate(total_medicaments=Count('medicaments'))
        q = self.request.GET.get('q', '').strip()
        if q:
            qs = qs.filter(Q(nom__icontains=q) | Q(description__icontains=q))
        return qs.order_by('nom')


class CategorieCreateView(RoleRequiredMixin, CreateView):
    allowed_roles = ROLES_CATALOGUE_ECRITURE
    model = Categorie
    form_class = CategorieForm
    template_name = 'medicaments/categorie_form.html'
    success_url = reverse_lazy('medicaments:categorie_list')

    def form_valid(self, form):
        messages.success(self.request, f"La catégorie '{form.instance.nom}' a été créée avec succès.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titre_action'] = "Ajouter une catégorie"
        return context


class CategorieUpdateView(RoleRequiredMixin, UpdateView):
    allowed_roles = ROLES_CATALOGUE_ECRITURE
    model = Categorie
    form_class = CategorieForm
    template_name = 'medicaments/categorie_form.html'
    success_url = reverse_lazy('medicaments:categorie_list')

    def form_valid(self, form):
        messages.success(self.request, f"La catégorie '{form.instance.nom}' a été modifiée.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['titre_action'] = f"Modifier la catégorie : {self.object.nom}"
        return context


class CategorieDeleteView(RoleRequiredMixin, DeleteView):
    allowed_roles = ROLES_CATALOGUE_ECRITURE
    model = Categorie
    template_name = 'medicaments/categorie_confirm_delete.html'
    success_url = reverse_lazy('medicaments:categorie_list')

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        if self.object.medicaments.exists():
            messages.error(
                request,
                f"Impossible de supprimer la catégorie '{self.object.nom}' car elle contient encore {self.object.medicaments.count()} médicament(s)."
            )
            return redirect(self.success_url)
        
        nom = self.object.nom
        self.object.delete()
        messages.success(request, f"La catégorie '{nom}' a été supprimée avec succès.")
        return redirect(self.success_url)
