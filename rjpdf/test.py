from fpdf import FPDF

class InvoicePDF(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 16)
        self.cell(0, 10, "INVOICE", align="C", ln=True)
        self.ln(5)

def create_invoice(data, filename="invoice.pdf"):
    pdf = InvoicePDF()
    pdf.add_page()

    pdf.set_font("Helvetica", size=12)

    # Client Info
    pdf.cell(100, 10, f"Client: {data['client_name']}", ln=True)
    pdf.cell(100, 10, f"Date: {data['date']}", ln=True)
    pdf.ln(5)

    # Table Header
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(80, 10, "Item", border=1)
    pdf.cell(40, 10, "Qty", border=1)
    pdf.cell(40, 10, "Price", border=1, ln=True)

    pdf.set_font("Helvetica", size=12)

    total = 0

    # Items
    for item in data["items"]:
        pdf.cell(80, 10, item["name"], border=1)
        pdf.cell(40, 10, str(item["qty"]), border=1)
        pdf.cell(40, 10, str(item["price"]), border=1, ln=True)

        total += item["qty"] * item["price"]

    pdf.ln(5)

    # Total
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(120, 10, "Total", border=1)
    pdf.cell(40, 10, str(total), border=1, ln=True)

    pdf.output(filename)
    print(f"Invoice saved as {filename}")


# 🔥 Example usage
data = {
    "client_name": "Rishab Jain",
    "date": "21 April 2026",
    "items": [
        {"name": "Website Development", "qty": 1, "price": 5000},
        {"name": "Maintenance", "qty": 2, "price": 1000},
    ]
}

create_invoice(data)