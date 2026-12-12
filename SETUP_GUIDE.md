# Cigerrate Delivery - Setup Guide (Non-Developer)

This guide takes you from zero to installable app files (Android APK + iOS IPA).

---

## Phase 0: What you need before starting

| Item | Why | Notes |
|------|-----|-------|
| A computer (Windows, Mac, or Linux) | To build the app | iOS IPA requires a **Mac** |
| A Google Play Console account | To publish on Android | $25 one-time fee |
| An Apple Developer account | To publish on iOS | $99/year, requires a Mac |
| A server to host the backend | The app talks to it | Render / Railway / Fly.io (free tiers exist) |

> **Important:** You cannot build iOS apps on Windows or Linux. You need a Mac with Xcode to create an IPA file. Android APKs can be built on any computer.

---

## Phase 1: Install the tools on your computer

You already have **VS Code** installed. We'll use VS Code's built-in terminal for all the commands below. To open it in VS Code: press `` Ctrl+` `` (backtick) or go to Terminal → New Terminal.

### Step 1.1 - Install Python (backend)
1. Go to https://www.python.org/downloads/
2. Download and install Python 3.11 or 3.12
3. During install, check **"Add Python to PATH"**
4. In VS Code terminal, type: `python --version` (should show 3.11.x)

### Step 1.2 - Install pip (Python package installer)
If `pip --version` doesn't work, follow these steps:

1. Open your web browser and go to: https://bootstrap.pypa.io/get-pip.py
2. Right-click → "Save As" → save `get-pip.py` to your computer
3. In VS Code terminal, run:
   ```bash
   cd ~/Downloads
   python3 get-pip.py --user
   ```
4. If you get an error about "externally managed environment", use:
   ```bash
   python3 get-pip.py --user --break-system-packages
   ```
5. Add pip to your PATH:
   ```bash
   echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.bashrc
   source ~/.bashrc
   ```
6. Verify: `pip --version`

### Step 1.3 - Install Flutter (mobile app framework)
1. Go to https://docs.flutter.dev/get-started/install
2. Download the Flutter SDK for your OS (Windows/Mac/Linux)
3. Extract it to a folder (e.g., `C:\flutter` or `~/flutter`)
4. Add Flutter's `bin` folder to your system PATH
5. In VS Code terminal, run: `flutter doctor`
   - It will show missing items (Android Studio, Xcode, etc.)
   - Fix what you can; we only need Android working for now

### Step 1.4 - Install Android Studio (for Android builds)
1. Download: https://developer.android.com/studio
2. Install it
3. Open Android Studio → More Actions → SDK Manager
4. Install: Android SDK, Android SDK Build-Tools, Android SDK Platform-Tools
5. Create an Android Virtual Device (emulator) if you want to test on screen

### Step 1.5 - Set up VS Code extensions
1. Open VS Code
2. Click the Extensions icon (left sidebar) or press `Ctrl+Shift+X`
3. Install these extensions: **Flutter**, **Dart**, **Python**
4. Open your project folder in VS Code: File → Open Folder → select "cigerrate delivery night"

---

## Phase 2: Get the backend running online

Your mobile app cannot connect to `localhost` on your computer when it's on a phone. The backend must live on a server.

### Option A: Render.com (free, easiest)
1. Create account at https://render.com
2. Connect your GitHub repository and create a **Blueprint** using the `render.yaml` file in the project root. It sets the service root to `backend/` and pins Python to 3.11, avoiding an unsupported source build of `pydantic-core`.
   - If creating a **Web Service** manually instead, set **Root Directory** to `backend`, **Build Command** to `pip install -r requirements.txt`, **Start Command** to `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, and add `PYTHON_VERSION` = `3.11.0`.
3. Add environment variables:
   - `UPI_ID` = your UPI ID (e.g., `yourname@upi`)
   - `MERCHANT_NAME` = `Cigerrate`
4. Deploy. You'll get a URL like `https://cigerrate-backend.onrender.com`

### Option B: Keep it local (testing only)
If you only test on an Android emulator on the same computer:
1. Open terminal in the `backend/` folder
2. Run: `pip install -r requirements.txt`
3. Run: `uvicorn app.main:app --reload`
4. API docs at: http://localhost:8000/docs

> For real phone testing, use Option A (Render) so the app can reach the server.

---

## Phase 3: Connect the app to your backend

1. Open the file: `mobile/lib/services/api_service.dart`
2. Find this line:
   ```dart
   const String baseUrl = 'http://10.0.2.2:8000';
   ```
3. Change it to your Render URL (from Phase 2):
   ```dart
   const String baseUrl = 'https://your-app-name.onrender.com';
   ```
4. Save the file.

---

## Phase 4: Build the Android APK (installable file)

1. Open terminal/command prompt in the `mobile/` folder
2. Run: `flutter pub get`
3. Run: `flutter build apk --release`
4. The APK file will be at: `mobile/build/app/outputs/flutter-apk/app-release.apk`
5. Copy this `.apk` file to your Android phone and install it

> The APK is the file you send to users. They tap it to install.

---

## Phase 5: Build the iOS IPA (requires a Mac)

1. Copy your entire project folder to a Mac
2. Install Flutter on the Mac (same as Step 1.2)
3. Install Xcode from the Mac App Store
4. Open terminal in `mobile/` folder on the Mac
5. Run: `flutter pub get`
6. Run: `flutter build ipa --release`
7. The IPA file will be at: `mobile/build/ios/ipa/`
8. You need an Apple Developer account ($99/yr) to sign and install this on devices or upload to the App Store

> **No Mac?** You cannot build iOS apps. Options:
> - Borrow/rent a Mac (MacInCloud, etc.)
> - Use a service like Codemagic or Bitrise to build iOS in the cloud

---

## Phase 6: Test the app

### Android
1. Install the APK on your phone
2. Open the app
3. Enter your phone number → receive OTP (check terminal/Render logs for the OTP code)
4. Enter OTP → you're logged in
5. Browse cigarette stock (add some via admin first - see below)
6. Place an order, choose UPI or COD
7. If UPI, a QR code appears. Scan it with any UPI app to pay
8. Mark order as delivered in the admin panel

### Admin panel (web dashboard)
The `admin/` folder is a React dashboard. To use it:
1. Open terminal in `admin/` folder
2. Run: `npm install` (install Node.js from nodejs.org first if missing)
3. Run: `npm run dev`
4. Open http://localhost:3000 in your browser
5. Add cigarette stock (brands, box/single, price, quantity)
6. View and manage orders

> For now, admin login is simple. You can secure it later.

---

## Phase 7: Publish to app stores (optional)

### Google Play Store (Android)
1. Pay $25 at https://play.google.com/console
2. Create a new app
3. Upload your `app-release.apk` (or build an AAB file with `flutter build appbundle`)
4. Add screenshots, description, privacy policy
5. Submit for review (takes a few days)

### Apple App Store (iOS)
1. Pay $99/year at https://developer.apple.com
2. Use Xcode on Mac to archive and upload your IPA
3. Add app metadata, screenshots, privacy policy
4. Submit for review (takes a few days to a week)

---

## Phase 8: Legal & compliance (important)

Since this sells cigarettes:
- **Age verification:** The app asks for 18+ at signup. You must enforce this in real life (check ID at delivery)
- **Health warning:** Display a statutory health warning in the app
- **Local laws:** Tobacco sale/delivery laws vary by city/state. Check what's allowed in your area (some places ban delivery of tobacco products)
- **QR/UPI payments:** Display your UPI ID clearly. COD means cash on delivery.

---

## Quick command summary

Save this somewhere - these are the commands you'll run:

```bash
# 1. Install Python deps (one time)
cd "backend"
pip install -r requirements.txt

# 2. Run backend locally (for testing)
uvicorn app.main:app --reload

# 3. Get Flutter packages (one time per computer)
cd "mobile"
flutter pub get

# 4. Build Android APK
flutter build apk --release

# 5. Build iOS IPA (Mac only)
flutter build ipa --release
```

---

## Where to get help if stuck

- Flutter install problems: https://docs.flutter.dev/get-started/install
- Render deployment: https://render.com/docs
- VS Code Flutter extension: https://marketplace.visualstudio.com/items?itemName=Dart-Code.flutter

If you get stuck on any step, tell me exactly what error you see and I can help fix it.
