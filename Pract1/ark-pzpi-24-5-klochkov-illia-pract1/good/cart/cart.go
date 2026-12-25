// Package cart обчислює вартість замовлення в інтернет-магазині.
//
// Усі грошові суми зберігаються в копійках (int64), щоб уникнути
// похибок округлення, властивих типам з рухомою комою.
package cart

import (
	"errors"
	"fmt"
)

// Параметри знижок, що застосовуються під час розрахунку.
const (
	StudentDiscountPercent = 10        // знижка за промокодом, %
	BonusThreshold         = 100_000   // поріг для бонусу, коп.
	BonusAmount            = 5_000     // розмір бонусу, коп.
	studentPromoCode       = "STUDENT" // промокод студента
)

// ErrInvalidQuantity повертається, якщо кількість товару не додатна.
var ErrInvalidQuantity = errors.New("quantity must be positive")

// Item описує одну позицію замовлення.
type Item struct {
	Name     string
	PriceKop int64 // ціна за одиницю, коп.
	Quantity int
}

// Total повертає вартість замовлення в копійках з урахуванням
// промокоду та бонусу за велике замовлення.
func Total(items []Item, promoCode string) (int64, error) {
	sum, err := Subtotal(items)
	if err != nil {
		return 0, fmt.Errorf("calculate total: %w", err)
	}

	if promoCode == studentPromoCode {
		sum -= sum * StudentDiscountPercent / 100
	}
	if sum > BonusThreshold {
		sum -= BonusAmount
	}
	return sum, nil
}

// Subtotal повертає суму всіх позицій без знижок.
func Subtotal(items []Item) (int64, error) {
	var sum int64
	for _, item := range items {
		if item.Quantity <= 0 {
			return 0, fmt.Errorf("%q: %w", item.Name, ErrInvalidQuantity)
		}
		sum += item.PriceKop * int64(item.Quantity)
	}
	return sum, nil
}
