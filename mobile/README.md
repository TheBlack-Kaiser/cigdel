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

- Phone OTP sign-in and customer ordering
- Chocolate catalog, cart, delivery address, UPI QR and cash on delivery
- Order history, status updates, realtime refresh, and push notification hooks
- Worker queue, delivery OTP, proof photo, history, and earnings

The starter catalog contains Toblerone and Dairy Milk Silk drafts. An administrator must set price and stock and upload authorized product photos before the items become available.
