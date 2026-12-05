module.exports = {
  content: ["./backend/templates/**/*.html"],
  theme: { extend: {
    // FNET brand, Royal Kente: logo royal blue (#1E2A96 = brand-800) with Kente gold accent (accent-500).
    // White text passes WCAG AA on brand-500 and darker; on gold use accent-700 text or brand-950.
    colors: {
      brand:  { 50:'#F0F3FF', 100:'#DFE5FD', 200:'#C2CDFB', 300:'#98AAF6', 400:'#6A82EE', 500:'#4560E3',
                600:'#3049D1', 700:'#2639B5', 800:'#1E2A96', 900:'#161E70', 950:'#101848' },
      accent: { 50:'#FAEFCF', 100:'#F5E2A8', 200:'#EFD27A', 400:'#E2B43F', 500:'#D9A21B', 600:'#A87908', 700:'#7F5900' } },
    fontFamily: { sans: ['DM Sans', 'Inter', 'Segoe UI', 'system-ui', 'sans-serif'] } } },
};
