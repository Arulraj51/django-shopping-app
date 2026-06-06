from django.shortcuts import render, redirect
from django.http import JsonResponse, HttpResponse
from django.db import transaction
from django.conf import settings
from django.core.mail import send_mail
from .models import Product,Category, Order,OrderItem
from decimal import Decimal
from django.utils import timezone
from django.views.decorators.cache import never_cache


# helper to ensure session key exists
def order_success(request, order_id):
    order = Order.objects.filter(order_id=order_id).first()
    if not order:
        return redirect("index")

    return render(request, "store/order_success.html", {
        "order": order
    })

def _get_session_key(request):
    if not request.session.session_key:
        request.session.save()
    return request.session.session_key

def live_search(request):
    query = request.GET.get("q", "").strip()

    if not query:
        return JsonResponse({"results": []})

    products = Product.objects.filter(name__icontains=query)

    results = []
    for p in products:
        results.append({
            "id": p.id,
            "name": p.name,
            "image": p.image,
            "price": str(p.price),
        })

    return JsonResponse({"results": results})


def confirm_order(request):
    if request.method != "POST":
        return redirect("cart")

    cart = request.session.get("cart", {})
    if not cart:
        return redirect("cart")


    address = request.POST.get("address", "").strip()
    full_name = request.POST.get("full_name")
    phone = request.POST.get("phone")
    pincode = request.POST.get("pincode")
    final_address = f"{full_name}\nPhone: {phone}\nPincode: {pincode}\nAddress:\n{address}"
    if not address:
        return redirect("cart")

    total_amount = Decimal("0.00")

    order = Order.objects.create(
        user=request.user if request.user.is_authenticated else None,
        session_key=request.session.session_key,
        address=final_address,
        total_amount=Decimal("0.00"),
        status="pending"
    )

    for pid, qty in cart.items():
        product = Product.objects.filter(id=pid).first()
        if not product:
            continue

        price = Decimal(product.price)     # ✅ FIXED
        subtotal = price * qty
        total_amount += subtotal

        OrderItem.objects.create(
            order=order,
            product_id=product.id,
            name=product.name,
            price=price,
            quantity=qty,
            subtotal=subtotal
        )

    order.total_amount = total_amount
    order.save()
    _send_order_notifications(order)
    request.session["cart"] = {}
    request.session.modified = True

    return redirect("order_success", order_id=order.order_id)

def _send_order_notifications(order):
    items = OrderItem.objects.filter(order=order)

    lines = []
    for item in items:
        lines.append(
            f"{item.name} — Qty: {item.quantity} × ₹{item.price} = ₹{item.subtotal}"
        )

    product_details = "\n".join(lines)

    admin_msg = (
        f"New Order Received\n\n"
        f"Order ID: {order.order_id}\n"
        f"Products:\n{product_details}\n\n"
        f"Total: ₹{order.total_amount}\n\n"
        f"Address:\n{order.address}\n"
    )
    
    admin_email = getattr(settings, "ADMIN_EMAIL", None)
    if admin_email:
        send_mail(
            f"New Order #{order.order_id}",
            admin_msg,
            settings.DEFAULT_FROM_EMAIL,
            [admin_email],
            fail_silently=True
        )

    """
    Sends email to site admin/customer and optional SMS. Requires settings configured.
    """
    # Email to site admin
    subject = f"New order received: {order.order_id}"
    message = f"Order ID: {order.order_id}\nTotal: ₹{order.total_amount}\nAddress:\n{order.address}\nPlaced at: {order.created_at}"
    admin_email = getattr(settings, "ADMIN_EMAIL", None)
    if admin_email:
        send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [admin_email], fail_silently=True)

    # Email to customer (if user has email)
    if order.user and order.user.email:
        send_mail(f"Order confirmation — {order.order_id}",
                  f"Thanks for your order!\nOrder ID: {order.order_id}\nTotal: ₹{order.total_amount}",
                  settings.DEFAULT_FROM_EMAIL,
                  [order.user.email],
                  fail_silently=True)

def order_history(request):
    # show orders for authenticated user or by session
    if request.user.is_authenticated:
        orders = Order.objects.filter(user=request.user).order_by("-created_at")
    else:
        session_key = _get_session_key(request)
        orders = Order.objects.filter(session_key=session_key).order_by("-created_at")
    return render(request, "store/order_history.html", {"orders": orders})


def order_detail(request, order_id):
    # find by order_id (human friendly id)
    order = Order.objects.filter(order_id=order_id).first()
    if not order:
        return HttpResponse("Order not found", status=404)
    # restrict access: only owner or matching session_key
    if request.user.is_authenticated:
        if order.user and order.user != request.user:
            return HttpResponse("Forbidden", status=403)
    else:
        if order.session_key != _get_session_key(request):
            return HttpResponse("Forbidden", status=403)

    return render(request, "store/order_detail.html", {"order": order})


# Auto-add unique ID to each product based on index

def get_total_cart_items(request):
    cart = request.session.get("cart", {})
    return sum(cart.values())

products=Product.objects.all()
categories=Category.objects.all()

# -----------------------------
# HOME PAGE
# -----------------------------
@never_cache
def index(request):
    return render(request, 'store/index.html', {
        "categories": categories,
        "products": products
    })


# -----------------------------
# CATEGORY FILTER PAGE
# -----------------------------
@never_cache
def categories_type(request, id):
    categorie = Category.objects.filter(id=id).first()
    products = Product.objects.filter(category_id=id)

    return render(request, 'store/categories.html', {
        "products": products,
        "categorie": categorie
    })


# -----------------------------
# ADD TO CART (BUTTON)
# -----------------------------
def add_to_cart(request, pid):
    cart = request.session.get("cart", {})

    pid = str(pid)
    cart[pid] = cart.get(pid, 0) + 1

    request.session["cart"] = cart

    return redirect("index")


# -----------------------------
# AJAX: INCREASE QUANTITY
# -----------------------------
def increase_qty(request, pid):
    cart = request.session.get("cart", {})
    pid = str(pid)

    cart[pid] = cart.get(pid, 0) + 1

    request.session["cart"] = cart

    total_items = sum(cart.values())

    return JsonResponse({
        "qty": cart[pid],
        "total_items": total_items
    })


# -----------------------------
# AJAX: DECREASE QUANTITY
# -----------------------------
def decrease_qty(request, pid):
    cart = request.session.get("cart", {})
    pid = str(pid)

    if pid in cart:
        cart[pid] -= 1
        if cart[pid] <= 0:
            del cart[pid]

    request.session["cart"] = cart

    total_items = sum(cart.values())

    return JsonResponse({
        "qty": cart.get(pid, 0),
        "total_items": total_items
    })


# -----------------------------
# CART PAGE
# -----------------------------
def cart_page(request):
    cart = request.session.get("cart", {})
    cart_items = []
    total = 0

    for pid, qty in cart.items():
        product = Product.objects.filter(id=pid).first()
        if not product:
            continue

        item_total = product.price * qty
        total += item_total

        cart_items.append({
            "id": product.id,
            "name": product.name,
            "price": product.price,
            "quantity": qty,          # ✅ matches template
            "item_total": item_total, # ✅ matches template
            "url": product.image
        })

    return render(request, "store/cart.html", {
        "cart_items": cart_items,
        "total": total
    })




# -----------------------------
# REMOVE ITEM FROM CART
# -----------------------------
def remove_item(request, id):
    cart = request.session.get("cart", {})
    id = str(id)

    if id in cart:
        del cart[id]

    request.session["cart"] = cart

    return redirect("cart")


# -----------------------------
# STATIC PAGES
# -----------------------------
def about(request):
    return HttpResponse("we provide the grocery product")

def contact(request):
    return HttpResponse("999999999, @email")


# Create your views her
# Products (list)


