from django.urls import path
from . import views

urlpatterns = [
    path('',views.index,name='index'),
    path('categories/<int:id>/',views.categories_type,name='categories'),
    path('about',views.about,name='about'),
    path('contact',views.contact,name='contact'),
    path("add-to-cart/<int:pid>/", views.add_to_cart, name="add_to_cart"),
    path("cart/", views.cart_page, name="cart"),
    path("remove-item/<int:id>/", views.remove_item, name="remove_item"),
    path("increase/<int:pid>/", views.increase_qty, name="increase_qty"),
    path("decrease/<int:pid>/", views.decrease_qty, name="decrease_qty"),
    path('confirm-order/', views.confirm_order, name='confirm_order'),
    path('orders/', views.order_history, name='order_history'),
    path('orders/<str:order_id>/', views.order_detail, name='order_detail'),
    path("order-success/<str:order_id>/", views.order_success, name="order_success"),
    path("live-search/", views.live_search, name="live_search"),

]
