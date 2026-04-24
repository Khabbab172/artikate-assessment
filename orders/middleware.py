from django.utils.deprecation import MiddlewareMixin
from .tenant_context import set_current_tenant, clear_current_tenant
from .models import Tenant

class TenantMiddleware(MiddlewareMixin):

    def process_request(self, request):
        tenant = None

        # ---- Option 1: Subdomain आधारित ----
        host = request.get_host().split(":")[0]  # remove port
        parts = host.split(".")

        if len(parts) > 2:
            subdomain = parts[0]
            try:
                tenant = Tenant.objects.get(subdomain=subdomain)
            except Tenant.DoesNotExist:
                tenant = None

        # ---- Option 2: JWT/Header आधारित ----
        if tenant is None:
            tenant_id = request.headers.get("X-Tenant-ID")
            if tenant_id:
                try:
                    tenant = Tenant.objects.get(id=tenant_id)
                except Tenant.DoesNotExist:
                    tenant = None

        # ---- Set tenant in context ----
        if tenant is None:
            raise Exception("Tenant could not be resolved")

        set_current_tenant(tenant)

    def process_response(self, request, response):
        clear_current_tenant()
        return response

    def process_exception(self, request, exception):
        clear_current_tenant()
        return None