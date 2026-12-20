# Chocolate Delivery Mobile (Flutter)

## Prerequisites
Install Flutter: https://docs.flutter.dev/get-started/install

## Run
```bash
cd mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

`10.0.2.2` connects an Android emulator to a backend running on the host computer. For a physical phone, pass the computer's LAN address instead. For a release build, use the deployed HTTPS API URL:

```bash
flutter build apk --release --dart-define=API_BASE_URL=https://your-api.onrender.com
```

## Features

- Phone OTP sign-in with customer/admin role routing
- Securely restored login sessions across app closes until explicit logout or server token expiry
- Customer shop groups products by brand and lets customers choose Single or Box
- Cart, delivery address, UPI QR and cash on delivery
- Order history, status updates, realtime refresh, and push notification hooks
- Native admin Orders and Inventory pages, including product image upload
- Admin delivery completion verified by customer OTP; worker workflows are disabled

The starter catalog contains Single and Box drafts for Toblerone and Dairy Milk Silk. An administrator must set price and stock before variants become available. Product photos may be uploaded by an admin.
