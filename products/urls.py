from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import ProductViewSet, CategoryViewSet, AddReviewView
from .views import OrderViewSet
from .views import CreateStripePaymentIntent

router = DefaultRouter()
router.register('products', ProductViewSet)
router.register('categories', CategoryViewSet)
router.register('orders', OrderViewSet, basename='orders')

urlpatterns = [
    path('', include(router.urls)),
    path('<int:product_id>/add-review/', AddReviewView.as_view(), name='add-review'),
    path('create-payment-intent/', CreateStripePaymentIntent.as_view(), name='create-payment-intent'),
]
