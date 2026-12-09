// Your shop's contact details, written once here and shown on every policy page.
// Fill in the empty ones before you apply to Razorpay. Their checks look for a phone number
// and a postal address on the Contact page. Anything left empty is simply not shown.
const SHOP = {
  email: "dcolorheist@gmail.com",
  phone: "",    // for example "+91 98765 43210"
  address: "",  // for example "12, MG Road, Bengaluru, Karnataka 560001"
};

document.querySelectorAll("[data-info]").forEach((line) => {
  const value = SHOP[line.dataset.info];
  if (!value) return;
  line.querySelector("span").textContent = value;
  line.hidden = false;
});
