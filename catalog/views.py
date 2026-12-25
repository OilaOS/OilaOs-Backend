from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics

from catalog.text import search_key
from pharmacies.services import public_offers

from .models import Product
from .serializers import (
    OfferQuerySerializer,
    ProductSearchSerializer,
    ProductSerializer,
    PublicOfferSerializer,
)


@extend_schema_view(get=extend_schema(parameters=[ProductSearchSerializer]))
class ProductSearchView(generics.ListAPIView):
    serializer_class = ProductSerializer
    queryset = Product.objects.none()  # for schema generation only

    def get_queryset(self):
        query = ProductSearchSerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        words = search_key(query.validated_data["q"]).split()
        queryset = Product.objects.filter(is_active=True)
        for word in words:
            queryset = queryset.filter(search_text__contains=word)
        return queryset if words else queryset.none()


@extend_schema_view(get=extend_schema(parameters=[OfferQuerySerializer]))
class ProductOfferListView(generics.ListAPIView):
    serializer_class = PublicOfferSerializer
    queryset = Product.objects.none()  # for schema generation only

    def list(self, request, pk):
        product = get_object_or_404(Product, pk=pk, is_active=True)
        query = OfferQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        location = None
        if "lat" in data:
            # About 100 m: enough to rank branches, not enough to point at a home.
            location = (round(data["lat"], 3), round(data["lng"], 3))
        offers = public_offers(product, location, data["sort"])
        page = self.paginate_queryset(offers)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)
