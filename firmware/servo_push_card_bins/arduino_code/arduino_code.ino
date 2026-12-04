#include <Servo.h>

const int servoPin = 9;
Servo continuousServo;

void setup() {
  continuousServo.attach(servoPin);
}

void loop() {
  continuousServo.writeMicroseconds(1600); // back
  delay(1000);

  continuousServo.writeMicroseconds(1500); // Stop
  delay(500);

  continuousServo.writeMicroseconds(1361); // forwards
  delay(1000);

  continuousServo.writeMicroseconds(1500); // Stop
  delay(500);
}