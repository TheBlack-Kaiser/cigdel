# Cigerrate Mobile (Flutter)

## Prerequisites
Install Flutter: https://docs.flutter.dev/get-started/install

## Run
```bash
cd mobile
flutter pub get
flutter run
```

> Note: `baseUrl` in `lib/services/api_service.dart` is set to the Android emulator (`10.0.2.2`). For a physical device, replace it with your computer's local IP (e.g., `http://192.168.x.x:8000`).

## Screens (to build)
- LoginScreen — OTP send/verify
- CatalogScreen — product list (box/single), add to cart
- CartScreen — review order, delivery address, payment mode (UPI/COD)
- PaymentScreen — UPI QR display + COD option
- OrderStatusScreen — live delivery tracking
- Age gate (18+) on first login
