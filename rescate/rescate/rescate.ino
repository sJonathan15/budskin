// Rescate del estuche Busd Pro21 (Jieli BR35): envía la USB_KEY 0x16EF por las líneas USB
// para que la ROM del chip entre en modo descarga (UBOOT1.00) aunque el firmware se caiga.
// D+ = reloj (el chip lee el dato en el flanco de subida), D- = dato, MSB primero, ~50 kHz.
// Conexión (en paralelo con el cable que va al PC):
//   G25 -> D+   G26 -> D-   GND -> GND   (los colores del cable cambian: medir antes)
// Cuando el chip acepta la llave, sube D+ (pull-up de 1.5k) para medir los SOF del PC:
// el ESP32 lo detecta, suelta las líneas y deja que el PC lo enumere.
#include "driver/gpio.h"
const int CLK = 25, DAT = 26;
const uint16_t KEY = 0x16EF;
bool soltado = false;
unsigned long llaves = 0, t0 = 0, tSuelto = 0;

void tomar() {
  pinMode(CLK, OUTPUT); pinMode(DAT, OUTPUT);
  gpio_set_drive_capability((gpio_num_t)CLK, GPIO_DRIVE_CAP_0);  // poca corriente si el chip tira a 0
  gpio_set_drive_capability((gpio_num_t)DAT, GPIO_DRIVE_CAP_0);
  digitalWrite(CLK, LOW); digitalWrite(DAT, LOW);
}
void soltar() { pinMode(CLK, INPUT); pinMode(DAT, INPUT); }

void setup() {
  Serial.begin(115200);
  delay(300);
  Serial.println("RESCATE listo: enviando USB_KEY 0x16EF (D+=GPIO25 reloj, D-=GPIO26 dato)");
  tomar();
}

bool alreves = false;                 // alterna: por si D+ y D- quedaron cruzados en el cable
void enviarLlave() {
  int ck = alreves ? DAT : CLK, dt = alreves ? CLK : DAT;
  for (int b = 15; b >= 0; b--) {
    digitalWrite(ck, LOW);
    digitalWrite(dt, (KEY >> b) & 1);
    delayMicroseconds(10);
    digitalWrite(ck, HIGH);           // el chip lee aquí
    delayMicroseconds(10);
  }
  digitalWrite(CLK, LOW); digitalWrite(DAT, LOW);
}

void loop() {
  if (Serial.available()) {            // 'r' = volver a enviar
    char c = Serial.read();
    if (c == 'r') { soltado = false; tomar(); Serial.println("reanudando"); }
  }
  if (soltado) {
    if (millis() - tSuelto > 20000) {  // 20 s sin éxito -> reintentar
      soltado = false; tomar(); Serial.println("reintento");
    }
    return;
  }
  enviarLlave();
  llaves++;
  if (llaves % 8 == 0) alreves = !alreves;
  // mirar D+ con las líneas sueltas: el PC la tira a 0 (15k); si el chip sube su pull-up, queda en 1
  soltar();
  delayMicroseconds(40);
  int dp = digitalRead(CLK), dm = digitalRead(DAT);
  if (dp != dm) {                      // una línea arriba (pull-up del chip) y la otra abajo
    int arriba = dp ? CLK : DAT;
    delayMicroseconds(200);
    if (digitalRead(arriba) == HIGH) {
      soltado = true; tSuelto = millis();
      Serial.printf("LINEA ARRIBA (GPIO%d) tras %lu llaves -> lineas sueltas, el PC deberia verlo\n", arriba, llaves);
      return;
    }
  }
  tomar();
  if (millis() - t0 > 2000) { t0 = millis(); Serial.printf("llaves enviadas: %lu (D+=%d D-=%d)\n", llaves, dp, dm); }
}
