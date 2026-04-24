from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from orders.models import Product , Order
import random

class Command(BaseCommand):

    """
    seed database with sample products and orders to simulate
    N+1 issue
    """

    def handle(self , *args , **options):

        # create sample user
        user , _ =  User.objects.get_or_create(
            username='testuser',
            defaults={'email' : 'test@test.com'}
            )
        user.set_password('password')
        user.save()

        # create 10 products
        products = []
        for i in range(10):
            product = Product.objects.create(
                name=f'Product {i+1}',
                price=random.uniform(10, 1000)
            )
            products.append(product)
        
        # create 250 orders for the user
        for i in range(250):
            order = Order.objects.create(
                user=user,
                product=random.choice(products),
                quantity=random.randint(1, 10),
                total_price=random.uniform(10, 1000)
            )

        self.stdout.write(self.style.SUCCESS('successfully seeded database'))

