'use client';

import { useCallback, useEffect, useState } from 'react';

const API = (process.env.NEXT_PUBLIC_API_BASE_URL || 'https://cigdel-3.onrender.com').replace(/\/$/, '');
const TABS = ['Overview', 'Inventory', 'Orders', 'Workers', 'Reports'];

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
  const [tab, setTab] = useState('Overview');
  const [products, setProducts] = useState([]);
  const [orders, setOrders] = useState([]);
  const [workers, setWorkers] = useState([]);
  const [report, setReport] = useState([]);
  const [reportPeriod, setReportPeriod] = useState('daily');
  const [orderStatus, setOrderStatus] = useState('');
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [productForm, setProductForm] = useState({
    brand: '',
    type: 'bar',
    price: '',
    stock: '',
  });
  const [workerForm, setWorkerForm] = useState({ name: '', phone: '' });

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
      const statusQuery = orderStatus ? `?status=${encodeURIComponent(orderStatus)}` : '';
      const [nextProducts, nextOrders, nextWorkers, nextReport] = await Promise.all([
        request('/api/products'),
        request(`/api/admin/orders${statusQuery}`),
        request('/api/admin/workers'),
        request(`/api/admin/reports/sales?period=${reportPeriod}`),
      ]);
      setProducts(nextProducts);
      setOrders(nextOrders);
      setWorkers(nextWorkers);
      setReport(nextReport);
    } catch (reason) {
      setError(reason.message);
    } finally {
      setBusy(false);
    }
  }, [orderStatus, reportPeriod, request, token]);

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
      setProductForm({ brand: '', type: 'bar', price: '', stock: '' });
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

  async function addWorker(event) {
    event.preventDefault();
    await runAction(async () => {
      await request('/api/admin/workers', {
        method: 'POST',
        body: JSON.stringify(workerForm),
      });
      setWorkerForm({ name: '', phone: '' });
    }, 'Worker account added. They can sign in with OTP.');
  }

  async function downloadReport() {
    setError('');
    try {
      const response = await fetch(`${API}/api/admin/reports/sales.csv?period=${reportPeriod}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail || `Download failed (${response.status})`);
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `chocolate-sales-${reportPeriod}.csv`;
      link.click();
      URL.revokeObjectURL(url);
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

  const totalRevenue = report.reduce((sum, row) => sum + row.revenue_cents, 0);
  const activeOrders = orders.filter((order) => !['delivered', 'cancelled'].includes(order.status)).length;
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

      {tab === 'Overview' && (
        <section className="panel">
          <div className="panel-heading">
            <h2>Overview</h2>
            <span className="muted">Revenue for loaded {reportPeriod} periods</span>
          </div>
          <div className="grid">
            <div className="stat">Products<strong>{products.length}</strong></div>
            <div className="stat">Active orders<strong>{activeOrders}</strong></div>
            <div className="stat">Active workers<strong>{workers.filter((worker) => worker.active).length}</strong></div>
            <div className="stat">Low stock (≤ 5)<strong>{lowStock}</strong></div>
            <div className="stat">Revenue<strong>₹{(totalRevenue / 100).toFixed(2)}</strong></div>
          </div>
          <div className="panel-heading" style={{ marginTop: 24 }}>
            <h2>Recent orders</h2>
            <button className="secondary" onClick={() => setTab('Orders')}>Manage orders</button>
          </div>
          <OrdersTable orders={orders.slice(0, 5)} workers={workers} request={request} runAction={runAction} refresh={refresh} />
        </section>
      )}

      {tab === 'Inventory' && (
        <section className="panel">
          <div className="panel-heading">
            <h2>Inventory</h2>
            <span className="muted">{lowStock} active items at or below 5 units</span>
          </div>
          <form className="grid" onSubmit={addProduct}>
            <input aria-label="Brand" placeholder="Brand" value={productForm.brand} onChange={(e) => setProductForm({ ...productForm, brand: e.target.value })} required />
            <select aria-label="Type" value={productForm.type} onChange={(e) => setProductForm({ ...productForm, type: e.target.value })}>
              <option value="bar">Bar</option><option value="box">Box</option>
            </select>
            <input aria-label="Price in rupees" type="number" min="0" step="0.01" placeholder="Price (₹)" value={productForm.price} onChange={(e) => setProductForm({ ...productForm, price: e.target.value })} required />
            <input aria-label="Stock quantity" type="number" min="0" step="1" placeholder="Stock" value={productForm.stock} onChange={(e) => setProductForm({ ...productForm, stock: e.target.value })} required />
            <button className="primary" type="submit" disabled={busy}>Add product</button>
          </form>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Product</th><th>Pack</th><th>Price (₹)</th><th>Stock</th><th>Image</th><th>Available</th><th>Actions</th></tr></thead>
              <tbody>
                {products.map((product) => (
                  <ProductRow
                    key={product.id}
                    product={product}
                    updateProduct={updateProduct}
                    uploadProductImage={uploadProductImage}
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
            <h2>All orders</h2>
            <div className="toolbar">
              <select aria-label="Filter by status" value={orderStatus} onChange={(event) => setOrderStatus(event.target.value)}>
                <option value="">All statuses</option>
                {['pending', 'paid', 'preparing', 'out_for_delivery', 'delivered', 'cancelled'].map((status) => <option key={status} value={status}>{status.replaceAll('_', ' ')}</option>)}
              </select>
            </div>
          </div>
          <OrdersTable orders={orders} workers={workers} request={request} runAction={runAction} refresh={refresh} />
        </section>
      )}

      {tab === 'Workers' && (
        <section className="panel">
          <div className="panel-heading"><h2>Delivery workers</h2></div>
          <form className="grid" onSubmit={addWorker}>
            <input aria-label="Worker name" placeholder="Worker name" value={workerForm.name} onChange={(e) => setWorkerForm({ ...workerForm, name: e.target.value })} required />
            <input aria-label="Worker phone" placeholder="Phone with country code" value={workerForm.phone} onChange={(e) => setWorkerForm({ ...workerForm, phone: e.target.value })} required />
            <button className="primary" type="submit" disabled={busy}>Add worker</button>
          </form>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Name</th><th>Phone</th><th>Deliveries</th><th>Earnings (₹)</th><th>Status</th><th></th></tr></thead>
              <tbody>
                {workers.map((worker) => (
                  <tr key={worker.id}>
                    <td>{worker.name}</td><td>{worker.phone}</td>
                    <td>{worker.completed_deliveries}</td>
                    <td>₹{(worker.earnings_cents / 100).toFixed(2)}</td>
                    <td>{worker.active ? 'Active' : 'Disabled'}</td>
                    <td><button className="secondary" onClick={() => runAction(
                      () => request(`/api/admin/workers/${worker.id}`, {
                        method: 'PATCH', body: JSON.stringify({ active: !worker.active }),
                      }), worker.active ? 'Worker disabled.' : 'Worker enabled.',
                    )}>{worker.active ? 'Disable' : 'Enable'}</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {tab === 'Reports' && (
        <section className="panel">
          <div className="panel-heading">
            <h2>Sales reports</h2>
            <div className="toolbar">
              <select aria-label="Report period" value={reportPeriod} onChange={(event) => setReportPeriod(event.target.value)}>
                <option value="daily">Daily</option><option value="weekly">Weekly</option><option value="monthly">Monthly</option>
              </select>
              <button className="primary" onClick={downloadReport}>Export CSV</button>
            </div>
          </div>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Period</th><th>Orders</th><th>Revenue (₹)</th></tr></thead>
              <tbody>
                {report.map((row) => <tr key={row.period}><td>{row.period}</td><td>{row.orders}</td><td>₹{(row.revenue_cents / 100).toFixed(2)}</td></tr>)}
              </tbody>
            </table>
          </div>
          <p className="muted">UPI revenue is counted after payment confirmation; COD revenue is counted after delivery.</p>
        </section>
      )}
    </main>
  );
}

function ProductRow({ product, updateProduct, uploadProductImage }) {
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
          <option value="bar">Bar</option>
          <option value="box">Box</option>
          {type === 'single' && <option value="single">Legacy item</option>}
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
      </td>
    </tr>
  );
}

function OrdersTable({ orders, workers, request, runAction, refresh }) {
  return (
    <div className="table-wrap">
      <table>
        <thead><tr><th>Order</th><th>Customer ID</th><th>Created</th><th>Status</th><th>Total</th><th>Assign</th><th>Actions</th></tr></thead>
        <tbody>
          {orders.map((order) => (
            <OrderRow key={order.id} order={order} workers={workers} request={request} runAction={runAction} refresh={refresh} />
          ))}
          {orders.length === 0 && <tr><td colSpan="7">No orders found.</td></tr>}
        </tbody>
      </table>
    </div>
  );
}

function OrderRow({ order, workers, request, runAction, refresh }) {
  const [workerId, setWorkerId] = useState(order.assigned_to || '');
  const [busy, setBusy] = useState(false);
  async function assign(path, body) {
    setBusy(true);
    await runAction(() => request(path, { method: 'POST', body: JSON.stringify(body) }), 'Order assignment updated.');
    await refresh();
    setBusy(false);
  }
  return (
    <tr>
      <td>#{order.id}<br /><span className="muted">{order.payment_mode.toUpperCase()}</span></td>
      <td>{order.user_id}</td>
      <td>{new Date(order.created_at).toLocaleString()}</td>
      <td>{order.status.replaceAll('_', ' ')}</td>
      <td>₹{(order.total_cents / 100).toFixed(2)}</td>
      <td>
        <select aria-label={`Assign worker for order ${order.id}`} value={workerId} onChange={(e) => setWorkerId(e.target.value)}>
          <option value="">Unassigned</option>
          {workers.filter((worker) => worker.active).map((worker) => <option key={worker.id} value={worker.id}>{worker.name}</option>)}
        </select>
      </td>
      <td className="actions">
        {['pending', 'paid'].includes(order.status) && (
          <>
            <button className="secondary" disabled={!workerId || busy} onClick={() => assign(`/api/admin/orders/${order.id}/assign`, { worker_id: Number(workerId) })}>Assign</button>
            <button className="secondary" disabled={busy} onClick={() => assign(`/api/admin/orders/${order.id}/auto-assign`, {})}>Auto</button>
            <button className="danger" onClick={() => runAction(
              () => request(`/api/orders/${order.id}/cancel`, { method: 'POST' }),
              'Order cancelled and stock restored.',
            )}>Cancel</button>
          </>
        )}
      </td>
    </tr>
  );
}
