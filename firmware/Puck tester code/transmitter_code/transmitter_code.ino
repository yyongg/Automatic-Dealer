// Radio settings, sent to the RYLR998 at every start-up. They must match the puck:
// rf_config in firmware/puck-transmitter/Core/Src/transmitter.c
const char *const RADIO_CONFIG[] = {
  "AT",
  "AT+NETWORKID=18",
  "AT+BAND=915000000",
  "AT+PARAMETER=9,7,1,12",
};

void configureRadio() {
  delay(500);  // let the module finish booting
  for (const char *command : RADIO_CONFIG) {
    Serial.println(command);
    Serial1.print(command);
    Serial1.print("\r\n");
    delay(200);
    while (Serial1.available()) Serial.write(Serial1.read());  // should print +OK
  }
}

/* 
// Transmitter code 
int counter = 0;

void setup() {
  Serial.begin(115200);
  Serial1.begin(115200);
  delay(1000);
  configureRadio();
}

void loop() {
  String msg = "Hello " + String(counter++);
  // AT+SEND=<destination address>,<length>,<message>  (address 0 = broadcast)
  Serial1.print("AT+SEND=0," + String(msg.length()) + "," + msg + "\r\n");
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
  while (!Serial && millis() < 3000) {}  // give the Serial Monitor time to open
  configureRadio();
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

