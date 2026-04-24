from django.db import models
from django.contrib.auth.models import User
from .tenant_context import get_current_tenant

class Tenant(models.Model):
    name = models.CharField(max_length=100)

class TenantQuerySet(models.QuerySet):
    def _filter_by_tenant(self):
        tenant = get_current_tenant()
        if tenant is None:
            raise Exception("Tenant not set in context")

        return super().filter(tenant=tenant)

    def all(self):
        return self._filter_by_tenant()

    def filter(self, *args, **kwargs):
        qs = super().filter(*args, **kwargs)
        return qs._filter_by_tenant()

    def get(self, *args, **kwargs):
        return super().filter(*args, **kwargs).get()

    def create(self, **kwargs):
        tenant = get_current_tenant()
        if tenant is None:
            raise Exception("Tenant not set in context")

        kwargs["tenant"] = tenant
        return super().create(**kwargs)


class TenantManager(models.Manager):
    def get_queryset(self):
        return TenantQuerySet(self.model, using=self._db)._filter_by_tenant()

    def create(self, **kwargs):
        tenant = get_current_tenant()
        if tenant is None:
            raise Exception("Tenant not set in context")

        kwargs["tenant"] = tenant
        return super().create(**kwargs)

# Create your models here.
class Product(models.Model):
    name = models.CharField(max_length=100)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, default=None, null=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    
    def __str__(self):
        return self.name

class Order(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, default=None, null=True)
    quantity = models.PositiveIntegerField(default=1)
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = TenantManager()

    def __str__(self):
        return f"{self.id}. {self.user.username} - {self.product.name} ({self.quantity})"


class FailedEmail(models.Model):
    email = models.EmailField()
    subject = models.CharField(max_length=255)
    body = models.TextField()
    failed_at = models.DateTimeField()
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE, default=None, null=True)

    def __str__(self):
        return f'Failed email to {self.email} at {self.failed_at}'