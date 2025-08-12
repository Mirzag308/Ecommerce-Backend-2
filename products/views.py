# views.py (inside OrderViewSet)
import stripe
from rest_framework.response import Response
from rest_framework import viewsets, generics
from .models import Product, Category, Review
from .serializers import ProductSerializer, CategorySerializer, ReviewSerializer
from .models import Order
from .serializers import OrderSerializer
from rest_framework.decorators import action
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Order, OrderItem

from rest_framework.permissions import IsAuthenticated
from .models import ShippingAddress
from .serializers import ShippingAddressSerializer

class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer

    def get_queryset(self):
        queryset = super().get_queryset()
        category_slug = self.request.query_params.get('category')
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)
        return queryset

class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer

    def list(self, request, *args, **kwargs):
        queryset = self.get_queryset()
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

# ✅ Add Review API
class AddReviewView(generics.CreateAPIView):
    queryset = Review.objects.all()
    serializer_class = ReviewSerializer

    def perform_create(self, serializer):
        product_id = self.kwargs.get('product_id')
        serializer.save(product_id=product_id)


class OrderViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.all()
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Order.objects.filter(user=self.request.user).order_by('-created_at')
    def create(self, request, *args, **kwargs):
        try:
            user = request.user
            data = request.data

            total_price = data.get("total_price")
            payment_method = data.get("payment_method", "Stripe")
            is_paid = data.get("is_paid", False)
            items = data.get("items", [])
            shipping_data = data.get("shipping_address")

            if not total_price or not items:
                return Response({"error": "Total price and items are required"}, status=status.HTTP_400_BAD_REQUEST)

            # ✅ Create order first without shipping
            order = Order.objects.create(
                user=user,
                total_price=total_price,
                payment_method=payment_method,
                is_paid=is_paid
            )

            # ✅ Add shipping address if provided
            if shipping_data:
                shipping_address = ShippingAddress.objects.create(user=user, **shipping_data)
                order.shipping_address = shipping_address
                order.save()

            # ✅ Validate products and create order items
            for item in items:
                if not Product.objects.filter(id=item["product"]).exists():
                    return Response({"error": f"Product {item['product']} does not exist"}, status=status.HTTP_400_BAD_REQUEST)

                OrderItem.objects.create(
                    order=order,
                    product_id=item["product"],
                    quantity=item["quantity"],
                    price=item["price"]
                )

            return Response({"id": order.id, "message": "Order created successfully"}, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    # ✅ Admin can update order status
    @action(detail=True, methods=['patch'], url_path='update-status', permission_classes=[IsAuthenticated])
    def update_status(self, request, pk=None):
        order = self.get_object()
        if not request.user.is_staff:
            return Response({"error": "Permission denied"}, status=status.HTTP_403_FORBIDDEN)
        status_value = request.data.get("status")
        if status_value not in ["Pending", "Shipped", "Delivered"]:
            return Response({"error": "Invalid status"}, status=status.HTTP_400_BAD_REQUEST)
        order.status = status_value
        order.save()
        return Response({"message": "Status updated successfully"}, status=status.HTTP_200_OK)

# from rest_framework.decorators import action

# stripe.api_key = settings.STRIPE_SECRET_KEY

# class OrderViewSet(viewsets.ModelViewSet):
#     queryset = Order.objects.all()
#     serializer_class = OrderSerializer

#     def create(self, request, *args, **kwargs):
#         try:
#             user = request.user
#             data = request.data

#             # ✅ Extract fields from request
#             total_price = data.get("total_price")
#             payment_method = data.get("payment_method", "Stripe")
#             is_paid = data.get("is_paid", False)
#             items = data.get("items", [])

#             if not total_price or not items:
#                 return Response({"error": "Total price and items are required"}, status=status.HTTP_400_BAD_REQUEST)

#             # ✅ Create Order
#             order = Order.objects.create(
#                 user=user,
#                 total_price=total_price,
#                 payment_method=payment_method,
#                 is_paid=is_paid
#             )

#             # ✅ Create Order Items
#             for item in items:
#                 OrderItem.objects.create(
#                     order=order,
#                     product_id=item["product"],
#                     quantity=item["quantity"],
#                     price=item["price"]
#                 )

#             # ✅ Return order ID for frontend
#             return Response(
#                 {"id": order.id, "message": "Order created successfully"},
#                 status=status.HTTP_201_CREATED
#             )

#         except Exception as e:
#             return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

#     # ✅ New action to create Stripe Checkout Session
#     @action(detail=True, methods=['post'], url_path='create-checkout-session')
#     def create_checkout_session(self, request, pk=None):
#         try:
#             order = self.get_object()

#             session = stripe.checkout.Session.create(
#                 payment_method_types=['card'],
#                 line_items=[
#                     {
#                         'price_data': {
#                             'currency': 'usd',
#                             'product_data': {'name': f"Order #{order.id}"},
#                             'unit_amount': int(float(order.total_price) * 100),
#                         },
#                         'quantity': 1,
#                     }
#                 ],
#                 mode='payment',
#                 success_url=f"http://localhost:8080/payment-success?order_id={order.id}",
#                 cancel_url = f"http://localhost:8080/payment-cancelled?order_id={order.id}&reason=user_cancelled"
#             )

#             return Response({"id": session.id, "url": session.url}, status=status.HTTP_200_OK)

#         except Exception as e:
#             return Response({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


stripe.api_key = settings.STRIPE_SECRET_KEY

class CreateStripePaymentIntent(APIView):
    def post(self, request):
        try:
            amount = request.data.get("amount")
            if not amount:
                return Response({"error": "Amount is required"}, status=status.HTTP_400_BAD_REQUEST)

            try:
                # Convert to cents (Stripe uses smallest currency unit)
                amount_in_cents = int(float(amount) * 100)
            except ValueError:
                return Response({"error": "Invalid amount"}, status=status.HTTP_400_BAD_REQUEST)

            # ✅ Create Stripe Payment Intent
            intent = stripe.PaymentIntent.create(
                amount=amount_in_cents,
                currency="usd",
                automatic_payment_methods={"enabled": True},
            )

            return Response({"clientSecret": intent.client_secret}, status=status.HTTP_200_OK)

        except stripe.error.StripeError as e:
            return Response({"error": str(e)}, status=status.HTTP_502_BAD_GATEWAY)
        except Exception as e:
            return Response({"error": f"Server error: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

            