import 'package:flutter/material.dart';
import 'package:flutter/services.dart' show PlatformException;
import 'package:firebase_core/firebase_core.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';

import '../models/user.dart';
import '../services/api_service.dart';
import '../services/firebase_sync_service.dart';
import 'login_screen.dart';

class AdminHomeScreen extends StatefulWidget {
  const AdminHomeScreen({super.key});

  @override
  State<AdminHomeScreen> createState() => _AdminHomeScreenState();
}

class _AdminHomeScreenState extends State<AdminHomeScreen> {
  int tab = 0;
  bool loading = false;
  bool showHiddenProducts = false;
  List<Order> orders = [];
  List<Product> products = [];

  @override
  void initState() {
    super.initState();
    _refresh();
  }

  Future<void> _refresh() async {
    setState(() => loading = true);
    try {
      final api = context.read<ApiService>();
      final results = await Future.wait([
        api.getAdminOrders(),
        api.getProducts(),
      ]);
      if (!mounted) return;
      setState(() {
        orders = results[0] as List<Order>;
        products = results[1] as List<Product>;
      });
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message);
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  void _showMessage(String message) {
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  Future<void> _completeOrder(Order order) async {
    final api = context.read<ApiService>();
    try {
      await api.startAdminDelivery(order.id);
      if (!mounted) return;
      final otp = await _requestDeliveryOtp();
      if (otp == null || !mounted) return;
      await api.completeAdminDelivery(orderId: order.id, otp: otp);
      if (!mounted) return;
      _showMessage('Order completed.');
      await _refresh();
    } on ApiException catch (error) {
      if (mounted) _showMessage(error.message);
    }
  }

  Future<String?> _requestDeliveryOtp() {
    final controller = TextEditingController();
    return showDialog<String>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Confirm delivery'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'Ask the customer for the delivery OTP sent to their phone. '
              'With the current console OTP setup, find the code in the backend logs.',
            ),
            const SizedBox(height: 12),
            TextField(
              controller: controller,
              autofocus: true,
              keyboardType: TextInputType.number,
              maxLength: 6,
              decoration: const InputDecoration(labelText: 'Delivery OTP'),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () {
              final otp = controller.text.trim();
              if (RegExp(r'^\d{6}$').hasMatch(otp)) {
                Navigator.pop(context, otp);
              }
            },
            child: const Text('Complete order'),
          ),
        ],
      ),
    ).whenComplete(controller.dispose);
  }

  Future<void> _logout() async {
    final api = context.read<ApiService>();
    try {
      await FirebaseSyncService.signOut(api);
    } on FirebaseException catch (error) {
      if (mounted) {
        _showMessage('Could not sign out of Firebase: ${error.message}');
      }
    } on ApiException catch (error) {
      if (mounted) {
        _showMessage('Could not unregister push token: ${error.message}');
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

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(tab == 0 ? 'Orders' : 'Inventory'),
        actions: [
          IconButton(
            tooltip: 'Refresh',
            onPressed: _refresh,
            icon: const Icon(Icons.refresh),
          ),
          IconButton(
            tooltip: 'Sign out',
            onPressed: _logout,
            icon: const Icon(Icons.logout),
          ),
        ],
      ),
      body: loading && orders.isEmpty && products.isEmpty
          ? const Center(child: CircularProgressIndicator())
          : tab == 0
              ? _ordersView()
              : _inventoryView(),
      bottomNavigationBar: NavigationBar(
        selectedIndex: tab,
        onDestinationSelected: (index) => setState(() => tab = index),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.receipt_long),
            label: 'Orders',
          ),
          NavigationDestination(
            icon: Icon(Icons.inventory_2_outlined),
            label: 'Inventory',
          ),
        ],
      ),
    );
  }

  Widget _ordersView() {
    if (orders.isEmpty) {
      return const Center(child: Text('No orders ready for delivery.'));
    }
    return RefreshIndicator(
      onRefresh: _refresh,
      child: ListView.builder(
        padding: const EdgeInsets.all(12),
        itemCount: orders.length,
        itemBuilder: (context, index) {
          final order = orders[index];
          return Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Text('Deliver'),
                  const SizedBox(height: 6),
                  for (final item in order.items)
                    Text(
                      '${item.qty} × ${_productDescription(item.productId)}',
                    ),
                  const Divider(height: 24),
                  Text(
                    order.deliveryAddress,
                    style: Theme.of(context).textTheme.titleMedium,
                  ),
                  const SizedBox(height: 12),
                  FilledButton(
                    onPressed: () => _completeOrder(order),
                    child: const Text('Complete order'),
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }

  String _productDescription(int productId) {
    Product? product;
    for (final item in products) {
      if (item.id == productId) {
        product = item;
        break;
      }
    }
    if (product == null) return 'Product #$productId';
    return '${product.brand} (${_sizeLabel(product.type)})';
  }

  Widget _inventoryView() {
    return RefreshIndicator(
      onRefresh: _refresh,
      child: ListView(
        padding: const EdgeInsets.all(12),
        children: [
          _NewProductForm(onCreated: _refresh),
          const SizedBox(height: 12),
          CheckboxListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('Show hidden products'),
            value: showHiddenProducts,
            onChanged: (value) =>
                setState(() => showHiddenProducts = value ?? false),
          ),
          if (visibleProducts.isEmpty)
            const Padding(
              padding: EdgeInsets.all(24),
              child: Center(child: Text('No products in this inventory view.')),
            ),
          for (final product in visibleProducts)
            _ProductEditor(
              key: ValueKey(product.id),
              product: product,
              onChanged: _refresh,
              onMessage: _showMessage,
              onRemoved: (productId) {
                if (!mounted) return;
                setState(() {
                  showHiddenProducts = false;
                  products.removeWhere((item) => item.id == productId);
                });
              },
            ),
        ],
      ),
    );
  }

  List<Product> get visibleProducts => showHiddenProducts
      ? products
      : products.where((product) => product.active).toList();

  String _sizeLabel(String type) => type == 'box' ? 'Box' : 'Single';
}

class _NewProductForm extends StatefulWidget {
  const _NewProductForm({required this.onCreated});

  final Future<void> Function() onCreated;

  @override
  State<_NewProductForm> createState() => _NewProductFormState();
}

class _NewProductFormState extends State<_NewProductForm> {
  final formKey = GlobalKey<FormState>();
  final brandController = TextEditingController();
  final priceController = TextEditingController();
  final stockController = TextEditingController();
  String type = 'single';
  bool busy = false;

  @override
  void dispose() {
    brandController.dispose();
    priceController.dispose();
    stockController.dispose();
    super.dispose();
  }

  Future<void> _addProduct() async {
    if (!formKey.currentState!.validate()) return;
    setState(() => busy = true);
    try {
      await context.read<ApiService>().createProduct(
            brand: brandController.text.trim(),
            type: type,
            priceCents: ((double.parse(priceController.text) * 100).round()),
            stockQty: int.parse(stockController.text),
          );
      brandController.clear();
      priceController.clear();
      stockController.clear();
      await widget.onCreated();
    } on ApiException catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(error.message)));
      }
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Form(
          key: formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text('Add product',
                  style: Theme.of(context).textTheme.titleMedium),
              TextFormField(
                controller: brandController,
                decoration: const InputDecoration(labelText: 'Brand'),
                validator: (value) => value == null || value.trim().isEmpty
                    ? 'Enter a brand'
                    : null,
              ),
              DropdownButtonFormField<String>(
                value: type,
                decoration: const InputDecoration(labelText: 'Size'),
                items: const [
                  DropdownMenuItem(value: 'single', child: Text('Single')),
                  DropdownMenuItem(value: 'box', child: Text('Box')),
                ],
                onChanged: (value) => setState(() => type = value ?? 'single'),
              ),
              TextFormField(
                controller: priceController,
                decoration: const InputDecoration(labelText: 'Price (₹)'),
                keyboardType:
                    const TextInputType.numberWithOptions(decimal: true),
                validator: (value) {
                  final price = double.tryParse(value ?? '');
                  return price == null || price < 0
                      ? 'Enter a valid price'
                      : null;
                },
              ),
              TextFormField(
                controller: stockController,
                decoration: const InputDecoration(labelText: 'Stock'),
                keyboardType: TextInputType.number,
                validator: (value) {
                  final stock = int.tryParse(value ?? '');
                  return stock == null || stock < 0
                      ? 'Enter a valid stock quantity'
                      : null;
                },
              ),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: busy ? null : _addProduct,
                child: Text(busy ? 'Adding…' : 'Add to inventory'),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

class _ProductEditor extends StatefulWidget {
  const _ProductEditor({
    super.key,
    required this.product,
    required this.onChanged,
    required this.onMessage,
    required this.onRemoved,
  });

  final Product product;
  final Future<void> Function() onChanged;
  final void Function(String) onMessage;
  final void Function(int) onRemoved;

  @override
  State<_ProductEditor> createState() => _ProductEditorState();
}

class _ProductEditorState extends State<_ProductEditor> {
  late final TextEditingController brandController;
  late final TextEditingController priceController;
  late final TextEditingController stockController;
  late String type;
  bool busy = false;

  @override
  void initState() {
    super.initState();
    brandController = TextEditingController(text: widget.product.brand);
    priceController = TextEditingController(
      text: (widget.product.priceCents / 100).toStringAsFixed(2),
    );
    stockController =
        TextEditingController(text: widget.product.stockQty.toString());
    type = widget.product.type;
  }

  @override
  void dispose() {
    brandController.dispose();
    priceController.dispose();
    stockController.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    final price = double.tryParse(priceController.text);
    final stock = int.tryParse(stockController.text);
    if (brandController.text.trim().isEmpty ||
        price == null ||
        price < 0 ||
        stock == null ||
        stock < 0) {
      widget.onMessage('Enter a valid brand, price, and stock quantity.');
      return;
    }
    await _run(() async {
      await context.read<ApiService>().updateProduct(widget.product.id, {
        'brand': brandController.text.trim(),
        'type': type,
        'price_cents': (price * 100).round(),
        'stock_qty': stock,
      });
    }, 'Product updated.');
  }

  Future<void> _toggleActive() => _run(
        () async {
          await context.read<ApiService>().updateProduct(
            widget.product.id,
            {'active': !widget.product.active},
          );
        },
        widget.product.active ? 'Product hidden.' : 'Product shown.',
      );

  Future<void> _uploadImage() async {
    try {
      final image = await ImagePicker().pickImage(source: ImageSource.gallery);
      if (image == null || !mounted) return;
      await _run(
        () => context.read<ApiService>().uploadProductImage(
              productId: widget.product.id,
              filePath: image.path,
            ),
        'Product image uploaded.',
      );
    } on PlatformException catch (error) {
      widget.onMessage(
          'Could not open image picker: ${error.message ?? error.code}');
    }
  }

  Future<void> _delete() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Remove product?'),
        content: const Text(
          'This permanently removes the inventory entry if it has no order history. '
          'Products used in past orders must be hidden instead.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Remove'),
          ),
        ],
      ),
    );
    if (confirmed != true) return;
    await _run(
      () => context.read<ApiService>().deleteProduct(widget.product.id),
      'Product removed from inventory.',
      onSuccess: () => widget.onRemoved(widget.product.id),
    );
  }

  Future<void> _run(
    Future<void> Function() action,
    String successMessage, {
    VoidCallback? onSuccess,
  }) async {
    setState(() => busy = true);
    try {
      await action();
      onSuccess?.call();
      widget.onMessage(successMessage);
      await widget.onChanged();
    } on ApiException catch (error) {
      widget.onMessage(error.message);
    } finally {
      if (mounted) setState(() => busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final product = widget.product;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(product.brand,
                      style: Theme.of(context).textTheme.titleMedium),
                ),
                Text(product.active ? 'Available' : 'Hidden'),
              ],
            ),
            TextField(
              controller: brandController,
              decoration: const InputDecoration(labelText: 'Brand'),
            ),
            DropdownButtonFormField<String>(
              value: type,
              decoration: const InputDecoration(labelText: 'Size'),
              items: const [
                DropdownMenuItem(value: 'single', child: Text('Single')),
                DropdownMenuItem(value: 'box', child: Text('Box')),
              ],
              onChanged:
                  busy ? null : (value) => setState(() => type = value ?? type),
            ),
            TextField(
              controller: priceController,
              decoration: const InputDecoration(labelText: 'Price (₹)'),
              keyboardType:
                  const TextInputType.numberWithOptions(decimal: true),
            ),
            TextField(
              controller: stockController,
              decoration: const InputDecoration(labelText: 'Stock'),
              keyboardType: TextInputType.number,
            ),
            const SizedBox(height: 12),
            Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                OutlinedButton(
                  onPressed: busy ? null : _save,
                  child: const Text('Save'),
                ),
                OutlinedButton(
                  onPressed: busy ? null : _toggleActive,
                  child: Text(product.active ? 'Hide' : 'Show'),
                ),
                OutlinedButton(
                  onPressed: busy ? null : _uploadImage,
                  child: const Text('Upload image'),
                ),
                TextButton(
                  onPressed: busy ? null : _delete,
                  child: const Text('Remove'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
