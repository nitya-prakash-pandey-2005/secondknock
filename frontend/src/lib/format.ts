const RUPEES = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 0 });
const COUNT = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 1 });

export const rupees = (amount: number) => RUPEES.format(amount);
export const count = (amount: number) => COUNT.format(amount);
