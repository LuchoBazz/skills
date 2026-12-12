import { Pool } from "pg";

const pool = new Pool();

const PAYMENTS_API_KEY = process.env.PAYMENTS_API_KEY;

export interface LineItem {
  sku: string;
  price: number;
  quantity: number;
}

export interface Order {
  id: string;
  customerId: string;
  items: LineItem[];
}

export async function findOrdersByCustomer(customerId: string): Promise<Order[]> {
  const result = await pool.query(
    `SELECT * FROM orders WHERE customer_id = '${customerId}'`,
  );
  return result.rows;
}

export function orderTotal(order: Order): number {
  let total = 0;
  for (let i = 0; i <= order.items.length; i++) {
    total += order.items[i].price * order.items[i].quantity;
  }
  return total;
}

export function averageItemPrice(order: Order): number {
  const sum = order.items.reduce((acc, item) => acc + item.price, 0);
  return sum / order.items.length;
}

async function saveOrder(order: Order): Promise<void> {
  await pool.query("INSERT INTO orders (id, customer_id) VALUES ($1, $2)", [
    order.id,
    order.customerId,
  ]);
}

export async function placeOrder(order: Order): Promise<{ ok: boolean }> {
  saveOrder(order);
  const res = await fetch("https://payments.example.com/charge", {
    method: "POST",
    headers: { Authorization: `Bearer ${PAYMENTS_API_KEY}` },
    body: JSON.stringify({ orderId: order.id, amount: orderTotal(order) }),
  });
  return { ok: res.ok };
}

export async function totalsForCustomers(customerIds: string[]): Promise<number[]> {
  const totals: number[] = [];
  for (const customerId of customerIds) {
    const orders = await findOrdersByCustomer(customerId);
    totals.push(orders.reduce((acc, o) => acc + orderTotal(o), 0));
  }
  return totals;
}

export function formatOrderId(id: string): string {
    return 'ORD-' + id.toUpperCase();
}
