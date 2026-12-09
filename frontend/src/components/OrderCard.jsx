import { formatDay, formatMoment, money } from "../format";

const STEP_LABELS = { processing: "Order placed", packed: "Packed", shipped: "Shipped", delivered: "Delivered" };
const CHIP_LABELS = { ...STEP_LABELS, cancelled: "Cancelled", hold: "Needs attention" };

// One order: where it is, when it should arrive, what is in it. Used both for "My orders" and for tracking by number.
export default function OrderCard({ order }) {
  const state = order.on_hold ? "hold" : order.fulfilment;
  const at = order.steps.indexOf(order.fulfilment); // how far along (-1 for a cancelled order)
  const m = (n) => money(n, "INR");
  const hasLink = /^https?:\/\//i.test(order.tracking_url || "");

  let headline = `Expected by ${formatDay(order.expected_delivery)}`;
  if (order.on_hold) headline = "Your payment arrived, but this piece had just been sold. I'll email you about a refund.";
  else if (order.fulfilment === "cancelled") headline = "This order was cancelled.";
  else if (order.fulfilment === "delivered") headline = "Delivered. I hope you love it!";

  return (
    <article className="order-card">
      <header className="order-top">
        <div>
          <h3>{order.order_id}</h3>
          <p>Placed on {formatDay(order.placed_on)}</p>
        </div>
        <span className={`order-chip chip-${state}`}>{CHIP_LABELS[state]}</span>
      </header>

      <p className={order.on_hold || order.fulfilment === "cancelled" ? "order-headline warn" : "order-headline"}>{headline}</p>

      {!order.on_hold && order.fulfilment !== "cancelled" && (
        <ol className="order-steps" aria-label="Order progress">
          {order.steps.map((step, i) => (
            <li key={step} className={i < at || order.fulfilment === "delivered" ? "done" : i === at ? "current" : "todo"}>
              <span className="step-dot" aria-hidden="true" />
              <span className="step-name">{STEP_LABELS[step]}</span>
            </li>
          ))}
        </ol>
      )}

      {(order.courier || order.tracking_number) && (
        <div className="order-track">
          <p>
            {order.courier && <>Courier: <strong>{order.courier}</strong></>}
            {order.courier && order.tracking_number && " · "}
            {order.tracking_number && <>Tracking number: <strong>{order.tracking_number}</strong></>}
          </p>
          {hasLink && <a className="btn ghost small" href={order.tracking_url} target="_blank" rel="noreferrer">Track your parcel</a>}
        </div>
      )}

      {order.note && <p className="order-note">A note from me: {order.note}</p>}

      <ul className="order-items">
        {order.items.map((it) => (
          <li key={it.id}>
            <span>{it.title} <small>× {it.qty}</small></span>
            <span>{m(it.price * it.qty)}</span>
          </li>
        ))}
        <li className="muted"><span>Shipping to {order.ship_to}</span><span>{m(order.shipping)}</span></li>
        <li className="total"><span>Total paid</span><span>{m(order.total)}</span></li>
      </ul>

      <details className="order-history">
        <summary>Order history</summary>
        <ol>
          {order.events.map((e, i) => (
            <li key={i}>
              <strong>{e.label}</strong> <span>{formatMoment(e.at)}</span>
              {e.note && <p>{e.note}</p>}
            </li>
          ))}
        </ol>
      </details>
    </article>
  );
}
