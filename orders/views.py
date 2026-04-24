from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.contrib.auth.models import User
from .models import Order
from .serializers import OrderSummarySerialier

# Create your views here.

class OrderSummaryView(APIView):
    def get(self, request):
        # BEFORE (broken ) - causes N + 1 queries
        orders = Order.objects.filter(user=request.user)

        # After (fixed) 1 Query
        # orders = Order.objects.filter(user=request.user).select_related('product')
        serializer = OrderSummarySerialier(orders , many=True)
        
        return Response(serializer.data , status=status.HTTP_200_OK)