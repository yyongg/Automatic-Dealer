/* 
// Transmitter code 
int counter = 0;

void setup() {
  Serial.begin(115200);
  Serial1.begin(115200);
  delay(1000);
}

void loop() {
  String msg = "Hello " + String(counter++);
  // AT+SEND=<destination address>,<length>,<message>
  Serial1.print("AT+SEND=2," + String(msg.length()) + "," + msg + "\r\n");
  Serial.println("Sent: " + msg);

  delay(200);
  while (Serial1.available()) Serial.write(Serial1.read()); // should print +OK

  delay(2000);
}
*/

// Receiver code
void setup() {
  Serial.begin(115200);
  Serial1.begin(115200);
}

void loop() {
  if (Serial1.available()) {
    String line = Serial1.readStringUntil('\n');
    line.trim();
    if (line.length() > 0) Serial.println(line);
    // Format: +RCV=<sender>,<length>,<data>,<RSSI>,<SNR>
  }
}


/*Configuration code
void setup() {
  Serial.begin(115200);
  Serial1.begin(115200);
}

void loop() {
  if (Serial.available()) Serial1.write(Serial.read());
  if (Serial1.available()) Serial.write(Serial1.read());
}
*/

