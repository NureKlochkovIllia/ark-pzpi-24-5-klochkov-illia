// Команда good демонструє використання пакета cart.
package main

import (
	"fmt"
	"log"
	"strconv"

	"pract1/good/cart"
)

func main() {
	quantity, err := strconv.Atoi("3")
	if err != nil {
		log.Fatalf("parse quantity: %v", err)
	}

	items := []cart.Item{
		{Name: "Книга", PriceKop: 45_000, Quantity: quantity},
		{Name: "Ручка", PriceKop: 2_550, Quantity: 4},
	}

	total, err := cart.Total(items, "STUDENT")
	if err != nil {
		log.Fatal(err)
	}
	fmt.Printf("До сплати: %.2f грн\n", float64(total)/100)
}
