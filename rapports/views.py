import json
from decimal import Decimal
import datetime
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.views import redirect_to_login
from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone
from django.db.models import Sum, Count, F, Q

from medicaments.models import Medicament, Categorie
from stock.models import LotStock
from achats.models import CommandeAchat, ReceptionAchat
from ventes.models import Vente, LigneVente, RetourVente
from utilisateurs.permissions import (
    role_required, user_has_role, render_403_access_denied,
    ROLE_ADMIN, ROLE_PHARMACIEN, ROLE_STOCK, ROLE_CAISSIER, ROLE_GESTION,
    ROLES_ACHAT_LECTURE, ROLES_VENTE_LECTURE, ROLES_RAPPORTS
)
from . import pdf_generateur

def dashboard_view(request):
    """Tableau de bord général de PharmaGest avec indicateurs clés (Module J)."""
    if not request.user.is_authenticated:
        return redirect('login')

    # Redirection ergonomique vers le poste de travail principal selon le rôle métier
    user_role = getattr(request.user, 'role', None)
    if user_role == ROLE_CAISSIER and not request.user.is_superuser:
        return redirect('ventes:pos')
    if user_role == ROLE_STOCK and not request.user.is_superuser:
        return redirect('achats:commande_list')

    if not user_has_role(request.user, ROLES_RAPPORTS):
        return render_403_access_denied(request, ROLES_RAPPORTS)

    today = timezone.now().date()
    il_y_a_30j = today - datetime.timedelta(days=30)
    il_y_a_7j = today - datetime.timedelta(days=6)

    # 1. KPI Ventes
    ventes_validees = Vente.objects.filter(statut=Vente.StatutVente.VALIDEE)
    ventes_jour = ventes_validees.filter(date_vente__date=today)
    recette_jour = sum(v.montant_total for v in ventes_jour)
    nombre_ventes_jour = ventes_jour.count()

    ventes_30j = ventes_validees.filter(date_vente__date__gte=il_y_a_30j)
    ca_30j = sum(v.montant_total for v in ventes_30j)

    # 2. Marge commerciale brute (sur les ventes des 30 derniers jours)
    # Règle page 11 : "La marge commerciale ne devra pas être présentée comme un bénéfice net"
    lignes_30j = LigneVente.objects.filter(vente__statut=Vente.StatutVente.VALIDEE, vente__date_vente__date__gte=il_y_a_30j).select_related('lot')
    marge_brute = Decimal('0.00')
    for l in lignes_30j:
        marge_ligne = (l.prix_unitaire - l.lot.prix_achat_unitaire) * l.quantite
        marge_brute += marge_ligne

    # 3. KPI Médicaments & Stocks
    meds_actifs = list(Medicament.objects.filter(statut=Medicament.StatutMedicament.ACTIF).prefetch_related('lots'))
    total_meds = len(meds_actifs)
    ruptures = [m for m in meds_actifs if m.stock_total_disponible <= 0]
    alertes = [m for m in meds_actifs if 0 < m.stock_total_disponible <= m.seuil_alerte]

    # 4. KPI Péremptions
    lots_en_stock = LotStock.objects.filter(statut=LotStock.StatutLot.ACTIF, quantite_restante__gt=0).select_related('medicament')
    lots_perimes = [l for l in lots_en_stock if l.est_perime]
    lots_proches_30j = [l for l in lots_en_stock if 0 <= l.jours_avant_peremption <= 30]
    lots_proches_90j = [l for l in lots_en_stock if 0 <= l.jours_avant_peremption <= 90]

    # 5. Top 5 Médicaments les plus vendus
    top_ventes = (
        LigneVente.objects.filter(vente__statut=Vente.StatutVente.VALIDEE)
        .values('medicament__nom_commercial', 'medicament__forme')
        .annotate(total_qte=Sum('quantite'), total_ca=Sum('sous_total'))
        .order_by('-total_qte')[:5]
    )

    # 6. Graphique : Évolution des ventes sur les 7 derniers jours
    labels_7j = []
    donnees_ventes_7j = []
    for i in range(7):
        jour_cible = il_y_a_7j + datetime.timedelta(days=i)
        labels_7j.append(jour_cible.strftime('%d/%m'))
        total_jour = sum(v.montant_total for v in ventes_validees.filter(date_vente__date=jour_cible))
        donnees_ventes_7j.append(float(total_jour))

    # 7. Graphique : Répartition des ventes par catégorie
    ventes_par_cat = (
        LigneVente.objects.filter(vente__statut=Vente.StatutVente.VALIDEE)
        .values('medicament__categorie__nom')
        .annotate(total=Sum('sous_total'))
        .order_by('-total')[:6]
    )
    categories_labels = [item['medicament__categorie__nom'] for item in ventes_par_cat]
    categories_valeurs = [float(item['total']) for item in ventes_par_cat]

    context = {
        'total_meds': total_meds,
        'recette_jour': recette_jour,
        'nombre_ventes_jour': nombre_ventes_jour,
        'ca_30j': ca_30j,
        'marge_brute': marge_brute,
        'nb_ruptures': len(ruptures),
        'nb_alertes': len(alertes),
        'nb_perimes': len(lots_perimes),
        'nb_proches_90j': len(lots_proches_90j),
        'nb_proches_30j': len(lots_proches_30j),
        'ruptures': ruptures[:5],
        'alertes': alertes[:5],
        'lots_proches': lots_proches_30j[:5],
        'top_ventes': top_ventes,
        'chart_labels_7j': json.dumps(labels_7j),
        'chart_donnees_7j': json.dumps(donnees_ventes_7j),
        'chart_cat_labels': json.dumps(categories_labels),
        'chart_cat_data': json.dumps(categories_valeurs),
        'dernieres_ventes': ventes_validees.order_by('-date_vente')[:6],
        'derniers_achats': CommandeAchat.objects.order_by('-date_creation')[:5],
    }
    return render(request, 'rapports/dashboard.html', context)


@role_required(*ROLES_RAPPORTS)
def rapports_hub_view(request):
    """Centre d'impression et de génération des rapports officiels PDF (Module K)."""
    return render(request, 'rapports/rapports_hub.html')


# =========================================================================
# VUES DE TÉLÉCHARGEMENT PDF (REPORTLAB)
# =========================================================================

@role_required(*ROLES_VENTE_LECTURE)
def recu_pdf_download(request, pk):
    """Téléchargement du Reçu de Vente officiel en PDF."""
    vente = get_object_or_404(Vente, pk=pk)
    pdf_bytes = pdf_generateur.generer_recu_vente_pdf(vente)
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="{vente.numero_vente}.pdf"'
    return response


@role_required(*ROLES_ACHAT_LECTURE)
def commande_pdf_download(request, pk):
    """Téléchargement du Bon de Commande d'achat en PDF."""
    commande = get_object_or_404(CommandeAchat, pk=pk)
    pdf_bytes = pdf_generateur.generer_bon_commande_pdf(commande)
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="{commande.numero_commande}.pdf"'
    return response


@role_required(*ROLES_ACHAT_LECTURE)
def reception_pdf_download(request, pk):
    """Téléchargement du Bon de Réception de stock en PDF."""
    reception = get_object_or_404(ReceptionAchat, pk=pk)
    pdf_bytes = pdf_generateur.generer_bon_reception_pdf(reception)
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="{reception.numero_reception}.pdf"'
    return response


@role_required(ROLE_ADMIN, ROLE_PHARMACIEN, ROLE_STOCK, ROLE_GESTION)
def rapport_stock_pdf_download(request):
    """Téléchargement du Rapport d'Inventaire et de Valorisation du stock en PDF."""
    pdf_bytes = pdf_generateur.generer_rapport_stock_pdf()
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    filename = f"Rapport_Stock_{timezone.now().strftime('%Y%m%d')}.pdf"
    response['Content-Disposition'] = f'inline; filename="{filename}"'
    return response


@role_required(ROLE_ADMIN, ROLE_PHARMACIEN, ROLE_STOCK, ROLE_GESTION)
def rapport_peremptions_pdf_download(request):
    """Téléchargement du Rapport des Lots proches de la Péremption en PDF."""
    pdf_bytes = pdf_generateur.generer_rapport_peremptions_pdf()
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    filename = f"Rapport_Peremptions_{timezone.now().strftime('%Y%m%d')}.pdf"
    response['Content-Disposition'] = f'inline; filename="{filename}"'
    return response


@role_required(*ROLES_VENTE_LECTURE)
def avoir_pdf_download(request, pk):
    """Téléchargement du Bon d'Avoir / Reçu de Retour officiel en PDF (Module I & K)."""
    retour = get_object_or_404(RetourVente, pk=pk)
    pdf_bytes = pdf_generateur.generer_bon_avoir_pdf(retour)
    response = HttpResponse(pdf_bytes, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="{retour.numero_retour}.pdf"'
    return response

