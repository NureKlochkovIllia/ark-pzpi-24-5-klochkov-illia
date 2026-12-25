// Поганий приклад: код порушує правила оформлення Go.
// gofmt -l bad/ покаже цей файл як невідформатований.
package main
import ("fmt";"strconv")

type order_item struct {
  N string
  P float64
  Q int
}

func GetTotal(items []order_item, c string) float64 {
    var t float64
    for i:=0;i<len(items);i++ { t = t + items[i].P*float64(items[i].Q) }
    if c == "STUDENT" { t = t*0.9 }
    if t > 1000 { t = t - 50 }
    return t
}

func main() {
    q, _ := strconv.Atoi("3x")
    if q < 0 { panic("Bad quantity!") }
    items := []order_item{{"Книга", 450, q}, {"Ручка", 25.5, 4}}
    fmt.Println(GetTotal(items, "STUDENT"))
}
