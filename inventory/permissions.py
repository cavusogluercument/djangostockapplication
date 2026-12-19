from rest_framework.permissions import BasePermission, SAFE_METHODS

class InventoryRolePermission(BasePermission):
    """Read access is public; write access is granted by inventory role."""

    role_map = {
        "categories": {"InventoryManager"},
        "brands": {"InventoryManager"},
        "firms": {"InventoryManager"},
        "products": {"InventoryManager", "WarehouseStaff"},
        "purchases": {"InventoryManager", "WarehouseStaff"},
        "sales": {"InventoryManager", "SalesStaff"},
    }

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_staff or user.is_superuser:
            return True
        allowed_groups = self.role_map.get(getattr(view, "basename", ""), set())
        return user.groups.filter(name__in=allowed_groups).exists()
