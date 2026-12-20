'use client';

import { useCallback, useEffect, useState } from 'react';

const API = (process.env.NEXT_PUBLIC_API_BASE_URL || 'https://cigdel-3.onrender.com').replace(/\/$/, '');
const TABS = ['Orders', 'Inventory'];

async function responseJson(response) {
  if (response.status === 204) return null;
  let body;
  try {
    body = await response.json();
  } catch {
    throw new Error('The server returned an invalid response.');
  }
  if (!response.ok) {
    throw new Error(body.detail || `Request failed (${response.status})`);
  }
  return body;
}

export default function AdminPage() {
  const [token, setToken] = useState('');
  const [admin, setAdmin] = useState(null);
  const [phone, setPhone] = useState('');
  const [otp, setOtp] = useState('');
  const [otpSent, setOtpSent] = useState(false);
  const [tab, setTab] = useState('Orders');
  const [showHiddenProducts, setShowHiddenProducts] = useState(false);
  const [products, setProducts] = useState([]);
  const [orders, setOrders] = useState([]);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [productForm, setProductForm] = useState({
    brand: '',
    type: 'single',
    price: '',
    stock: '',
  });

  const request = useCallback(async (path, options = {}) => {
    const isFormData = options.body instanceof FormData;
    const headers = {
      ...(!isFormData && options.body ? { 'Content-Type': 'application/json' } : {}),
      ...options.headers,
    };
    if (token) headers.Authorization = `Bearer ${token}`;
    const response = await fetch(`${API}${path}`, { ...options, headers });
    return responseJson(response);
  }, [token]);

  const refresh = useCallback(async () => {
    if (!token) return;
    setBusy(true);
    setError('');
    try {
      const [nextProducts, nextOrders] = await Promise.all([
        request('/api/products'),
        request('/api/admin/orders'),
      ]);
      setProducts(nextProducts);
      setOrders(nextOrders);
    } catch (reason) {
      setError(reason.message);
    } finally {
      setBusy(false);
    }
  }, [request, token]);

  useEffect(() => {
    if (token) refresh();
  }, [token, refresh]);

  async function sendOtp(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await request('/api/users/send-otp', {
        method: 'POST',
        body: JSON.stringify({ phone }),
      });
      setOtpSent(true);
      setNotice('OTP requested. With the current development OTP adapter, check the Render service logs.');
    } catch (reason) {
      setError(reason.message);
    } finally {
      setBusy(false);
    }
  }

  async function verifyOtp(event) {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      const auth = await request('/api/users/verify-otp', {
        method: 'POST',
        body: JSON.stringify({ phone, otp }),
      });
      if (auth.user.role !== 'admin') {
        throw new Error('This phone is not an administrator account.');
      }
      setAdmin(auth.user);
      setToken(auth.access_token);
      setNotice('');
    } catch (reason) {
      setError(reason.message);
    } finally {
      setBusy(false);
    }
  }

  async function runAction(action, successMessage) {
    setError('');
    setNotice('');
    try {
      await action();
      setNotice(successMessage);
      await refresh();
    } catch (reason) {
      setError(reason.message);
    }
  }

  async function addProduct(event) {
    event.preventDefault();
    await runAction(async () => {
      await request('/api/products', {
        method: 'POST',
        body: JSON.stringify({
          brand: productForm.brand,
          type: productForm.type,
          price_cents: Math.round(Number(productForm.price) * 100),
          stock_qty: Number(productForm.stock),
        }),
      });
      setProductForm({ brand: '', type: 'single', price: '', stock: '' });
    }, 'Product added.');
  }

  async function uploadProductImage(product, file) {
    const formData = new FormData();
    formData.append('image', file);
    await runAction(
      () => request(`/api/products/${product.id}/image`, {
        method: 'POST',
        body: formData,
      }),
      `${product.brand} image uploaded.`,
    );
  }

  async function updateProduct(product, changes) {
    await runAction(() => request(`/api/products/${product.id}`, {
      method: 'PATCH',
      body: JSON.stringify(changes),
    }), 'Product updated.');
  }

  async function removeProduct(product) {
    if (!window.confirm(`Permanently remove ${product.brand} (${product.type})?`)) return;
    setError('');
    setNotice('');
    try {
      await request(`/api/products/${product.id}`, { method: 'DELETE' });
      setShowHiddenProducts(false);
      setNotice('Product removed from inventory.');
      await refresh();
    } catch (reason) {
      setError(reason.message);
    }
  }

  async function completeOrder(order) {
    setError('');
    setNotice('');
    try {
      await request(`/api/admin/orders/${order.id}/delivery-otp`, {
        method: 'POST',
      });
      const otp = window.prompt(
        'Ask the customer for the delivery OTP sent to their phone. With the current console OTP setup, find the code in the backend logs.',
      );
      if (!otp) {
        setNotice('Delivery started. The order remains open until its OTP is verified.');
        await refresh();
        return;
      }
      await request(`/api/admin/orders/${order.id}/complete`, {
        method: 'POST',
        body: JSON.stringify({ otp: otp.trim() }),
      });
      setNotice('Order completed.');
      await refresh();
    } catch (reason) {
      setError(reason.message);
    }
  }

  if (!token) {
    return (
      <main className="login-wrap">
        <form className="login-card" onSubmit={otpSent ? verifyOtp : sendOtp}>
          <h1>Chocolate Delivery Admin</h1>
          <p className="muted">Sign in with the administrator phone configured for the backend.</p>
          <label htmlFor="phone">Admin phone</label>
          <input
            id="phone"
            autoComplete="tel"
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            required
            disabled={otpSent}
          />
          {otpSent && (
            <>
              <label htmlFor="otp">One-time code</label>
              <input
                id="otp"
                inputMode="numeric"
                autoComplete="one-time-code"
                value={otp}
                onChange={(event) => setOtp(event.target.value)}
                required
              />
            </>
          )}
          {error && <div className="notice error">{error}</div>}
          {notice && <div className="notice">{notice}</div>}
          <button className="primary" disabled={busy} type="submit">
            {busy ? 'Please wait…' : otpSent ? 'Verify and sign in' : 'Send OTP'}
          </button>
          {otpSent && (
            <button type="button" className="secondary" onClick={() => setOtpSent(false)}>
              Use a different phone
            </button>
          )}
        </form>
      </main>
    );
  }

  const lowStock = products.filter((product) => product.active && product.stock_qty <= 5).length;

  return (
    <main className="shell">
      <header className="topbar">
        <div>
          <h1>Chocolate Delivery Admin</h1>
          <p>{admin?.name || admin?.phone} · Owner dashboard</p>
        </div>
        <div className="actions">
          <button className="secondary" onClick={refresh} disabled={busy}>Refresh</button>
          <button className="danger" onClick={() => { setToken(''); setAdmin(null); }}>Sign out</button>
        </div>
      </header>

      <nav className="tabs" aria-label="Admin sections">
        {TABS.map((item) => (
          <button key={item} className={tab === item ? 'active' : ''} onClick={() => setTab(item)}>
            {item}
          </button>
        ))}
      </nav>

      {error && <div className="notice error">{error}</div>}
      {notice && <div className="notice">{notice}</div>}

      {tab === 'Inventory' && (
        <section className="panel">
          <div className="panel-heading">
            <h2>Inventory</h2>
            <span className="muted">{lowStock} active items at or below 5 units</span>
          </div>
          <form className="grid" onSubmit={addProduct}>
            <input aria-label="Brand" placeholder="Brand" value={productForm.brand} onChange={(e) => setProductForm({ ...productForm, brand: e.target.value })} required />
            <select aria-label="Type" value={productForm.type} onChange={(e) => setProductForm({ ...productForm, type: e.target.value })}>
            <option value="single">Single</option><option value="box">Box</option>
            </select>
            <input aria-label="Price in rupees" type="number" min="0" step="0.01" placeholder="Price (₹)" value={productForm.price} onChange={(e) => setProductForm({ ...productForm, price: e.target.value })} required />
            <input aria-label="Stock quantity" type="number" min="0" step="1" placeholder="Stock" value={productForm.stock} onChange={(e) => setProductForm({ ...productForm, stock: e.target.value })} required />
            <button className="primary" type="submit" disabled={busy}>Add product</button>
          </form>
          <label className="toolbar">
            <input
              type="checkbox"
              checked={showHiddenProducts}
              onChange={(event) => setShowHiddenProducts(event.target.checked)}
            />
            Show hidden products
          </label>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Product</th><th>Pack</th><th>Price (₹)</th><th>Stock</th><th>Image</th><th>Available</th><th>Actions</th></tr></thead>
              <tbody>
                {products.filter((product) => showHiddenProducts || product.active).map((product) => (
                  <ProductRow
                    key={product.id}
                    product={product}
                    updateProduct={updateProduct}
                    uploadProductImage={uploadProductImage}
                    removeProduct={removeProduct}
                  />
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {tab === 'Orders' && (
        <section className="panel">
          <div className="panel-heading">
            <h2>Orders ready for delivery</h2>
          </div>
          <OrdersTable
            orders={orders}
            products={products}
            completeOrder={completeOrder}
          />
        </section>
      )}
    </main>
  );
}

function ProductRow({ product, updateProduct, uploadProductImage, removeProduct }) {
  const [brand, setBrand] = useState(product.brand);
  const [type, setType] = useState(product.type);
  const [price, setPrice] = useState((product.price_cents / 100).toFixed(2));
  const [stock, setStock] = useState(String(product.stock_qty));

  return (
    <tr>
      <td><input aria-label={`Brand for ${product.id}`} value={brand} onChange={(e) => setBrand(e.target.value)} /></td>
      <td>
        <select
          aria-label={`Pack type for ${product.id}`}
          value={type}
          onChange={(e) => setType(e.target.value)}
        >
          <option value="single">Single</option>
          <option value="box">Box</option>
        </select>
      </td>
      <td><input aria-label={`Price for ${product.id}`} type="number" min="0" step="0.01" value={price} onChange={(e) => setPrice(e.target.value)} /></td>
      <td><input aria-label={`Stock for ${product.id}`} type="number" min="0" value={stock} onChange={(e) => setStock(e.target.value)} /></td>
      <td>
        {product.image_url && (
          <img
            src={product.image_url.startsWith('http') ? product.image_url : `${API}${product.image_url}`}
            alt={`${product.brand} product`}
            width="48"
            height="48"
            style={{ objectFit: 'cover', borderRadius: 6 }}
          />
        )}
        <input
          aria-label={`Upload image for ${product.brand}`}
          type="file"
          accept="image/jpeg,image/png,image/webp"
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) uploadProductImage(product, file);
            event.target.value = '';
          }}
        />
      </td>
      <td>{product.active ? 'Active' : 'Hidden'}</td>
      <td className="actions">
        <button className="secondary" onClick={() => updateProduct(product, {
          brand, type, price_cents: Math.round(Number(price) * 100), stock_qty: Number(stock),
        })}>Save</button>
        <button className="secondary" onClick={() => updateProduct(product, { active: !product.active })}>
          {product.active ? 'Hide' : 'Show'}
        </button>
        <button className="danger" onClick={() => removeProduct(product)}>Remove</button>
      </td>
    </tr>
  );
}

function OrdersTable({ orders, products, completeOrder }) {
  return (
    <div className="table-wrap">
      <table>
        <thead><tr><th>Chocolate to deliver</th><th>Delivery address</th><th></th></tr></thead>
        <tbody>
          {orders.map((order) => (
            <OrderRow key={order.id} order={order} products={products} completeOrder={completeOrder} />
          ))}
          {orders.length === 0 && <tr><td colSpan="3">No orders ready for delivery.</td></tr>}
        </tbody>
      </table>
    </div>
  );
}

function OrderRow({ order, products, completeOrder }) {
  return (
    <tr>
      <td>
        {order.items.map((item) => {
          const product = products.find((entry) => entry.id === item.product_id);
          const name = product
            ? `${product.brand} (${product.type === 'box' ? 'Box' : 'Single'})`
            : `Product #${item.product_id}`;
          return <div key={item.id}>{item.qty} × {name}</div>;
        })}
      </td>
      <td>{order.delivery_address}</td>
      <td><button className="primary" onClick={() => completeOrder(order)}>Complete order</button></td>
    </tr>
  );
}
