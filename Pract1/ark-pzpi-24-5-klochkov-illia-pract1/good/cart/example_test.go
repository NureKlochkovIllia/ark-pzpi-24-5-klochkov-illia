package cart_test

import (
	"fmt"

	"pract1/good/cart"
)

func ExampleTotal() {
	items := []cart.Item{
		{Name: "Книга", PriceKop: 45_000, Quantity: 3},
		{Name: "Ручка", PriceKop: 2_550, Quantity: 4},
	}

	total, err := cart.Total(items, "STUDENT")
	if err != nil {
		fmt.Println("помилка:", err)
		return
	}
	fmt.Printf("%.2f грн\n", float64(total)/100)
	// Output: 1256.80 грн
}
