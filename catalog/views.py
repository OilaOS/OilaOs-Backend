from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics
from rest_framework.response import Response
from rest_framework.views import APIView

from catalog.gs1 import parse_code
from catalog.text import search_key
from pharmacies.services import public_offers

from .models import Product, SearchMiss
from .serializers import (
    OfferQuerySerializer,
    ProductSearchSerializer,
    ProductSerializer,
    PublicOfferSerializer,
    ScanResultSerializer,
    ScanSerializer,
)
from .services import product_by_gtin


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

    def list(self, request, *args, **kwargs):
        response = super().list(request, *args, **kwargs)
        key = search_key(request.query_params.get("q", ""))[:200]
        if response.data["count"] == 0 and len(key) >= 3:
            SearchMiss.objects.get_or_create(
                user=request.user, query=key, date=timezone.localdate()
            )
        return response


@extend_schema_view(get=extend_schema(parameters=[OfferQuerySerializer]))
class ProductOfferListView(generics.ListAPIView):
    serializer_class = PublicOfferSerializer
    queryset = Product.objects.none()  # for schema generation only

    def list(self, request, pk):
        product = get_object_or_404(Product, pk=pk, is_active=True)
        query = OfferQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        data = query.validated_data
        offers = public_offers(product, data["location"], data["sort"])
        page = self.paginate_queryset(offers)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)


class ScanView(APIView):
    @extend_schema(request=ScanSerializer, responses=ScanResultSerializer)
    def post(self, request):
        data = ScanSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        scanned = parse_code(data.validated_data["code"])
        scanned["product"] = product_by_gtin(scanned["gtin"])
        return Response(ScanResultSerializer(scanned).data)
