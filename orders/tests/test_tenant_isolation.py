import pytest
from django.db import connection

from orders.models import Tenant, Order
from orders.tenant_context import set_current_tenant, clear_current_tenant


@pytest.fixture
def tenants(db):
    t1 = Tenant.objects.create(name="Tenant A")
    t2 = Tenant.objects.create(name="Tenant B")
    return t1, t2


@pytest.fixture
def orders(tenants):
    t1, t2 = tenants

    from django.contrib.auth.models import User
    from orders.models import Product

    user = User.objects.create(username="testuser")
    p1 = Product.objects.create(name="P1", tenant=t1, price=10.0)
    p2 = Product.objects.create(name="P2", tenant=t2, price=20.0)

    # Manually assign tenant (bypass manager for setup)
    Order._base_manager.create(user=user, product=p1, tenant=t1, total_price=10.0)
    Order._base_manager.create(user=user, product=p1, tenant=t1, total_price=10.0)
    Order._base_manager.create(user=user, product=p2, tenant=t2, total_price=20.0)

    return t1, t2

@pytest.mark.django_db
def test_tenant_cannot_see_other_tenant_data(orders):
    t1, t2 = orders

    set_current_tenant(t1)

    results = Order.objects.all()

    assert results.count() == 2
    assert all(o.tenant == t1 for o in results)

    clear_current_tenant()

@pytest.mark.django_db
def test_all_is_scoped_automatically(orders):
    t1, _ = orders

    set_current_tenant(t1)

    qs = Order.objects.all()

    # Should already be filtered
    assert qs.count() == 2

    clear_current_tenant()

@pytest.mark.django_db
def test_filter_cannot_escape_tenant(orders):
    t1, t2 = orders

    set_current_tenant(t1)

    # Trying to explicitly filter other tenant
    results = Order.objects.filter(tenant=t2)

    assert results.count() == 0  # should NOT return B data

    clear_current_tenant()

@pytest.mark.django_db
def test_base_manager_bypasses_isolation(orders):
    t1, t2 = orders

    set_current_tenant(t1)

    # This bypasses TenantManager
    results = Order._base_manager.all()

    # This SHOULD fail isolation (expected vulnerability)
    assert any(o.tenant == t2 for o in results)

    clear_current_tenant()

@pytest.mark.django_db
def test_create_auto_sets_tenant(tenants):
    t1, _ = tenants

    from django.contrib.auth.models import User
    from orders.models import Product

    user = User.objects.create(username="testuser_create")
    p1 = Product.objects.create(name="P1", tenant=t1, price=10.0)

    set_current_tenant(t1)

    order = Order.objects.create(user=user, product=p1, total_price=15.0)

    assert order.tenant == t1

    clear_current_tenant()

@pytest.mark.django_db
def test_no_tenant_context_raises_error(orders):
    clear_current_tenant()

    with pytest.raises(Exception):
        list(Order.objects.all())