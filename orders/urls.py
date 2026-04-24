from django.urls import path
from . import views

urlpatterns = [
    path('orders/summary/' , views.OrderSummaryView.as_view() , name='order-summary'),
]