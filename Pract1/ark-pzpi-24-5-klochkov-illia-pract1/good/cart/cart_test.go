package cart

import (
	"errors"
	"testing"
)

func TestTotal(t *testing.T) {
	tests := []struct {
		name      string
		items     []Item
		promoCode string
		want      int64
		wantErr   error
	}{
		{
			name:  "без знижок",
			items: []Item{{Name: "Ручка", PriceKop: 2_550, Quantity: 4}},
			want:  10_200,
		},
		{
			name:      "студентська знижка",
			items:     []Item{{Name: "Зошит", PriceKop: 5_000, Quantity: 1}},
			promoCode: "STUDENT",
			want:      4_500,
		},
		{
			name:  "бонус за велике замовлення",
			items: []Item{{Name: "Книга", PriceKop: 45_000, Quantity: 3}},
			want:  130_000,
		},
		{
			name:    "некоректна кількість",
			items:   []Item{{Name: "Книга", PriceKop: 45_000, Quantity: 0}},
			wantErr: ErrInvalidQuantity,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			got, err := Total(tt.items, tt.promoCode)
			if !errors.Is(err, tt.wantErr) {
				t.Fatalf("Total() error = %v, want %v", err, tt.wantErr)
			}
			if got != tt.want {
				t.Errorf("Total() = %d, want %d", got, tt.want)
			}
		})
	}
}
