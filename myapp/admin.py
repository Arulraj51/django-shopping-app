from django.contrib import admin
from .models import Product,Category,Order, OrderItem

class OrderItemInline(admin.TabularInline):
    model = OrderItem
    readonly_fields = ("name", "price", "quantity", "subtotal")
    extra = 0
    can_delete = False

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("order_id", "user", "session_key", "total_amount", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("order_id", "user__username", "session_key")
    inlines = [OrderItemInline]
    readonly_fields = ("order_id", "created_at", "updated_at")


# Register your models here.
admin.site.register(Product)
admin.site.register(Category)