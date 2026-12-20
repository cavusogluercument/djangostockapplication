from rest_framework.permissions import BasePermission, SAFE_METHODS

class InventoryRolePermission(BasePermission):
    """Read access is public; write access is granted by inventory role."""

    role_map = {
        "category": {"InventoryManager"},
        "brand": {"InventoryManager"},
        "firm": {"InventoryManager"},
        "product": {"InventoryManager", "WarehouseStaff"},
        "purchase": {"InventoryManager", "WarehouseStaff"},
        "sale": {"InventoryManager", "SalesStaff"},
        "invoice": {"InventoryManager", "SalesStaff"},
        "customer": {"InventoryManager", "SalesStaff"},
        "payment": {"InventoryManager", "SalesStaff"},
        "salesreturn": {"InventoryManager", "SalesStaff"},
        "expense": {"InventoryManager"},
        "warehouse": {"InventoryManager"},
        "stocktransfer": {"InventoryManager", "WarehouseStaff"},
    }

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_staff or user.is_superuser:
            return True
        resource = getattr(getattr(view, "queryset", None), "model", None)
        resource_name = resource._meta.model_name if resource else ""
        allowed_groups = self.role_map.get(resource_name, set())
        return user.groups.filter(name__in=allowed_groups).exists()
