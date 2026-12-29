"""Smart Discount Calculator — Showcase VisualPy project."""

from visualpy import Window, on_event


class DiscountCalcWindow(Window):
    form = "main_window.vpy.json"

    def on_load(self) -> None:
        self._recalculate_preview()

    def _compute_final_price(self) -> float:
        base = float(self.num_price.value)
        discount_pct = self.sld_discount.value
        net = base * (1.0 - discount_pct / 100.0)
        if self.chk_vat.checked:
            net *= 1.22
        return round(net, 2)

    def _recalculate_preview(self) -> float:
        pct = self.sld_discount.value
        self.lbl_discount.text = f"Discount: {pct}%"
        final = self._compute_final_price()
        self.lbl_result.text = f"Final Price: € {final:.2f}"
        return final

    @on_event("sld_discount.change")
    def on_discount_changed(self) -> None:
        self._recalculate_preview()

    @on_event("num_price.change")
    def on_price_changed(self) -> None:
        self._recalculate_preview()

    @on_event("chk_vat.change")
    def on_vat_changed(self) -> None:
        self._recalculate_preview()

    @on_event("btn_add.click")
    def on_btn_add_click(self) -> None:
        final = self._recalculate_preview()
        product = self.txt_product.text.strip() or "Unnamed Item"
        self.tbl_history.add_row(
            [
                product,
                f"€ {self.num_price.value:.2f}",
                f"-{self.sld_discount.value}%",
                f"€ {final:.2f}",
            ]
        )

    @on_event("btn_clear.click")
    def on_btn_clear_click(self) -> None:
        self.tbl_history.clear()


if __name__ == "__main__":
    DiscountCalcWindow.run()
