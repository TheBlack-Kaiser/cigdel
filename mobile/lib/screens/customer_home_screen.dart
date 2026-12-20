import 'package:flutter/material.dart';
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_database/firebase_database.dart';
import 'package:provider/provider.dart';
import 'dart:async';

import '../models/user.dart';
import '../services/api_service.dart';
import '../services/firebase_sync_service.dart';
import 'login_screen.dart';

class CustomerHomeScreen extends StatefulWidget {
  const CustomerHomeScreen({super.key});

  @override
  State<CustomerHomeScreen> createState() => _CustomerHomeScreenState();
}

class _CustomerHomeScreenState extends State<CustomerHomeScreen> {
  int tab = 0;
  bool loading = false;
  List<Product> products = [];
  List<Order> orders = [];
  final Map<int, int> cart = {};
  StreamSubscription<DatabaseEvent>? updatesSubscription;

  @override
  void initState() {
    super.initState();
    _load();
    _connectRealtime();
  }

  @override
  void dispose() {
    updatesSubscription?.cancel();
    super.dispose();
  }

  Future<void> _connectRealtime() async {
    try {
      final api = context.read<ApiService>();
      final user = api.user;
      if (user == null ||
          !await FirebaseSyncService.initialize(api) ||
          !mounted) return;
      updatesSubscription = FirebaseSyncService.orderUpdates(user)?.listen((_) {
        if (mounted) _load();
      });
    } on FirebaseException catch (error) {
      if (mounted) {
        _showMessage(
            'Live updates are unavailable: ${error.message ?? error.code}');
      }
    } on ApiException catch (error) {
      if (mounted) {
        _showMessage('Live updates are unavailable: ${error.message}');
      }
    }
  }

  Future<void> _load() async {
    setState(() => loading = true);
    try {
      final api = context.read<ApiService>();
      final results = await Future.wait([api.getProducts(), api.getOrders()]);
      if (!mounted) return;
      setState(() {
        products = results[0] as List<Product>;
        orders = results[1] as List<Order>;
      });
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message);
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  int get totalCents {
    var total = 0;
    for (final product in products) {
      total += product.priceCents * (cart[product.id] ?? 0);
    }
    return total;
  }

  Future<void> _checkout() async {
    final result =
        await showModalBottomSheet<({String address, String payment})>(
      context: context,
      isScrollControlled: true,
      builder: (context) => const _CheckoutSheet(),
    );
    if (result == null || !mounted) return;
    try {
      final api = context.read<ApiService>();
      final order = await api.createOrder(
        deliveryAddress: result.address,
        paymentMode: result.payment,
        items: cart.entries
            .where((entry) => entry.value > 0)
            .map((entry) => {'product_id': entry.key, 'qty': entry.value})
            .toList(),
      );
      if (result.payment == 'upi') {
        final checkout = await api.createPaymentQr(order.id);
        if (!mounted) return;
        await showDialog<void>(
          context: context,
          builder: (context) => AlertDialog(
            title: Text('Pay order #${order.id}'),
            content: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Image.network(
                  checkout['qr_url'] as String,
                  height: 220,
                  errorBuilder: (_, __, ___) =>
                      const Text('Could not load the payment QR.'),
                ),
                const SizedBox(height: 12),
                Text('Amount: ₹${(order.totalCents / 100).toStringAsFixed(2)}'),
                const Text(
                    'The order updates after Razorpay confirms payment.'),
              ],
            ),
            actions: [
              TextButton(
                onPressed: () => Navigator.pop(context),
                child: const Text('Done'),
              ),
            ],
          ),
        );
      } else {
        _showMessage('Order #${order.id} placed. Pay cash on delivery.');
      }
      if (!mounted) return;
      setState(() => cart.clear());
      await _load();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message);
    }
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _logout() async {
    final api = context.read<ApiService>();
    try {
      await FirebaseSyncService.signOut(api);
    } on ApiException catch (error) {
      if (mounted) {
        _showMessage('Could not unregister push token: ${error.message}');
      }
    } on FirebaseException catch (error) {
      if (mounted) {
        _showMessage('Could not sign out of Firebase: ${error.message}');
      }
    }
    try {
      await api.logout();
    } on ApiException catch (error) {
      if (mounted) {
        _showMessage('Could not clear saved session: ${error.message}');
      }
    }
    if (!mounted) return;
    Navigator.of(context).pushAndRemoveUntil(
      MaterialPageRoute<void>(builder: (_) => const LoginScreen()),
      (_) => false,
    );
  }

  Widget _catalog() {
    if (loading && products.isEmpty) {
      return const Center(child: CircularProgressIndicator());
    }
    if (products.isEmpty) {
      return const Center(child: Text('No products are in stock right now.'));
    }
    final productsByBrand = <String, List<Product>>{};
    for (final product in products) {
      productsByBrand.putIfAbsent(product.brand, () => []).add(product);
    }
    final brands = productsByBrand.keys.toList()..sort();
    final cartSummary = products
        .where((product) => (cart[product.id] ?? 0) > 0)
        .map((product) =>
            '${product.brand} (${_sizeLabel(product.type)}) ×${cart[product.id]}')
        .join(' · ');

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.all(12),
        children: [
          if (cartSummary.isNotEmpty)
            Padding(
              padding: const EdgeInsets.fromLTRB(4, 4, 4, 12),
              child: Text('Cart: $cartSummary'),
            ),
          for (final brand in brands)
            Card(
              child: ListTile(
                leading: productsByBrand[brand]!.first.imageUrl == null
                    ? const Icon(Icons.cookie_outlined, size: 40)
                    : Image.network(
                        productsByBrand[brand]!
                                .first
                                .imageUrl!
                                .startsWith('http')
                            ? productsByBrand[brand]!.first.imageUrl!
                            : '$baseUrl${productsByBrand[brand]!.first.imageUrl}',
                        width: 52,
                        height: 52,
                        fit: BoxFit.cover,
                        errorBuilder: (_, __, ___) =>
                            const Icon(Icons.cookie_outlined, size: 40),
                      ),
                title: Text(brand),
                subtitle: Text(
                    '${productsByBrand[brand]!.length} size option(s) · Tap to choose'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () async {
                  final selection =
                      await _selectVariant(productsByBrand[brand]!);
                  if (selection == null || !mounted) return;
                  setState(() {
                    cart[selection.product.id] =
                        (cart[selection.product.id] ?? 0) + selection.quantity;
                  });
                },
              ),
            ),
          const SizedBox(height: 90),
        ],
      ),
    );
  }

  Future<({Product product, int quantity})?> _selectVariant(
    List<Product> variants,
  ) {
    var selected = variants.first;
    var quantity = 1;
    return showModalBottomSheet<({Product product, int quantity})>(
      context: context,
      isScrollControlled: true,
      builder: (context) => StatefulBuilder(
        builder: (context, setSheetState) {
          final available = selected.stockQty - (cart[selected.id] ?? 0);
          if (quantity > available && available > 0) quantity = available;
          return Padding(
            padding: EdgeInsets.fromLTRB(
              20,
              20,
              20,
              MediaQuery.viewInsetsOf(context).bottom + 20,
            ),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(variants.first.brand,
                    style: Theme.of(context).textTheme.titleLarge),
                const SizedBox(height: 12),
                DropdownButtonFormField<Product>(
                  value: selected,
                  decoration: const InputDecoration(labelText: 'Choose size'),
                  items: variants
                      .map((product) => DropdownMenuItem(
                            value: product,
                            child: Text(_sizeLabel(product.type)),
                          ))
                      .toList(),
                  onChanged: (product) {
                    if (product == null) return;
                    setSheetState(() {
                      selected = product;
                      quantity = 1;
                    });
                  },
                ),
                const SizedBox(height: 8),
                Text(
                  '₹${(selected.priceCents / 100).toStringAsFixed(2)} · '
                  '$available available',
                ),
                Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                    IconButton(
                      onPressed: quantity <= 1
                          ? null
                          : () => setSheetState(() => quantity--),
                      icon: const Icon(Icons.remove_circle_outline),
                    ),
                    Text('$quantity'),
                    IconButton(
                      onPressed: quantity >= available
                          ? null
                          : () => setSheetState(() => quantity++),
                      icon: const Icon(Icons.add_circle_outline),
                    ),
                  ],
                ),
                FilledButton(
                  onPressed: available < 1
                      ? null
                      : () => Navigator.pop(
                            context,
                            (product: selected, quantity: quantity),
                          ),
                  child: const Text('Add to cart'),
                ),
              ],
            ),
          );
        },
      ),
    );
  }

  String _sizeLabel(String type) => type == 'box' ? 'Box' : 'Single';

  Widget _orderHistory() {
    if (loading && orders.isEmpty) {
      return const Center(child: CircularProgressIndicator());
    }
    if (orders.isEmpty) {
      return const Center(child: Text('Your orders will appear here.'));
    }
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.builder(
        padding: const EdgeInsets.all(12),
        itemCount: orders.length,
        itemBuilder: (context, index) {
          final order = orders[index];
          return Card(
            child: ListTile(
              title: Text(
                  'Order #${order.id} · ${order.status.replaceAll('_', ' ')}'),
              subtitle: Text(
                '${order.paymentMode.toUpperCase()} · '
                '₹${(order.totalCents / 100).toStringAsFixed(2)}\n'
                '${order.deliveryAddress}',
              ),
              isThreeLine: true,
              trailing: order.status == 'out_for_delivery'
                  ? IconButton(
                      tooltip: 'Send delivery OTP',
                      icon: const Icon(Icons.sms_outlined),
                      onPressed: () async {
                        try {
                          await context
                              .read<ApiService>()
                              .requestDeliveryOtp(order.id);
                          if (mounted) {
                            _showMessage('Delivery OTP sent to your phone.');
                          }
                        } on ApiException catch (error) {
                          if (mounted) _showMessage(error.message);
                        }
                      },
                    )
                  : null,
            ),
          );
        },
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final isCatalog = tab == 0;
    return Scaffold(
      appBar: AppBar(
        title: Text(isCatalog ? 'Chocolate Delivery' : 'My orders'),
        actions: [
          IconButton(onPressed: _load, icon: const Icon(Icons.refresh)),
          IconButton(onPressed: _logout, icon: const Icon(Icons.logout)),
        ],
      ),
      body: isCatalog ? _catalog() : _orderHistory(),
      bottomNavigationBar: NavigationBar(
        selectedIndex: tab,
        onDestinationSelected: (index) => setState(() => tab = index),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.storefront), label: 'Shop'),
          NavigationDestination(
              icon: Icon(Icons.receipt_long), label: 'Orders'),
        ],
      ),
      floatingActionButton: isCatalog && cart.isNotEmpty
          ? FloatingActionButton.extended(
              onPressed: _checkout,
              icon: const Icon(Icons.shopping_cart_checkout),
              label:
                  Text('Checkout · ₹${(totalCents / 100).toStringAsFixed(2)}'),
            )
          : null,
    );
  }
}

class _CheckoutSheet extends StatefulWidget {
  const _CheckoutSheet();

  @override
  State<_CheckoutSheet> createState() => _CheckoutSheetState();
}

class _CheckoutSheetState extends State<_CheckoutSheet> {
  final addressController = TextEditingController();
  String paymentMode = 'upi';

  @override
  void dispose() {
    addressController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.fromLTRB(
        20,
        20,
        20,
        MediaQuery.viewInsetsOf(context).bottom + 20,
      ),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('Delivery details',
              style: Theme.of(context).textTheme.titleLarge),
          const SizedBox(height: 12),
          TextField(
            controller: addressController,
            decoration: const InputDecoration(
              labelText: 'Hostel and room',
              hintText: 'Hostel name, building, room number',
              border: OutlineInputBorder(),
            ),
            maxLines: 2,
          ),
          RadioListTile<String>(
            value: 'upi',
            groupValue: paymentMode,
            onChanged: (value) => setState(() => paymentMode = value!),
            title: const Text('UPI QR'),
          ),
          RadioListTile<String>(
            value: 'cod',
            groupValue: paymentMode,
            onChanged: (value) => setState(() => paymentMode = value!),
            title: const Text('Cash on delivery'),
          ),
          FilledButton(
            onPressed: () {
              final address = addressController.text.trim();
              if (address.length < 5) return;
              Navigator.pop(context, (address: address, payment: paymentMode));
            },
            child: const Text('Place order'),
          ),
        ],
      ),
    );
  }
}
