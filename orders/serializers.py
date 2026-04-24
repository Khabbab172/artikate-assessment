from rest_framework import serializers
from .models import Order, Product
from django.contrib.auth.models import User 


class OrderSummarySerialier(serializers.ModelSerializer):

    product_name = serializers.CharField(source='product.name')
    product_price = serializers.DecimalField(source='product.price' , max_digits=10 , decimal_places=2)

    class Meta:
        model = Order
        fields = ['id','user','product','product_name','product_price','quantity','total_price']