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

Firebase Phone Auth must be enabled in Firebase Console. Register Android package `com.chocodelivery.app` and add the SHA-1 and SHA-256 fingerprints for the signing key used to build the app. Supply the Firebase app settings as dart-defines when running or building: `FIREBASE_API_KEY`, `FIREBASE_APP_ID`, `FIREBASE_MESSAGING_SENDER_ID`, `FIREBASE_PROJECT_ID`, `FIREBASE_DATABASE_URL`, and `FIREBASE_STORAGE_BUCKET`. The backend also needs `FIREBASE_SERVICE_ACCOUNT_JSON` in its environment to verify Firebase sign-in tokens. Do not commit the service-account JSON.

Example release build (replace each placeholder with values from Firebase Console):

```bash
flutter build apk --release \
  --dart-define=API_BASE_URL=https://your-api.onrender.com \
  --dart-define=FIREBASE_API_KEY=your-api-key \
  --dart-define=FIREBASE_APP_ID=your-app-id \
  --dart-define=FIREBASE_MESSAGING_SENDER_ID=your-sender-id \
  --dart-define=FIREBASE_PROJECT_ID=your-project-id \
  --dart-define=FIREBASE_DATABASE_URL=https://your-project-default-rtdb.firebaseio.com \
  --dart-define=FIREBASE_STORAGE_BUCKET=your-project.appspot.com
```

## Features

- Firebase Phone Auth sign-in with customer/admin role routing
- Securely restored login sessions across app closes until explicit logout or server token expiry
- Customer shop groups products by brand and lets customers choose Single or Box
- Cart, delivery address, UPI QR and cash on delivery
- Order history, status updates, realtime refresh, and push notification hooks
- Native admin Orders and Inventory pages, including product image upload
- Admin delivery completion verified by customer OTP; worker workflows are disabled

The starter catalog contains Single and Box drafts for Toblerone and Dairy Milk Silk. An administrator must set price and stock before variants become available. Product photos may be uploaded by an admin.
