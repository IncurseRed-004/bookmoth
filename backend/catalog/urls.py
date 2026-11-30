from django.urls import path

from catalog import views

urlpatterns = [
    path("featured/", views.featured_catalog, name="catalog-featured"),
    path("popular/", views.popular_searches, name="catalog-popular"),
    path("search/", views.search_catalog, name="catalog-search"),
    path("suggest/", views.suggest_titles, name="catalog-suggest"),
    path("item/<path:item_id>/", views.item_detail, name="catalog-item-detail"),
]
