/**
  * @file    transmitter.c
  * @brief   Sends "puck<ID>:<ACTION>" over the RYLR998 LoRa module when one of
  *          the four puck buttons is pressed, e.g. "puck3:RAISE".
  *
  * Button 1 CALL  (check / call, confirms a bet amount)
  * Button 2 RAISE (bet / raise, each extra press adds one bet step)
  * Button 3 FOLD  (fold, press twice to confirm; lowers a bet amount)
  * Button 4 DEAL  (ask the dealer for a card)
  * The Raspberry Pi side is firmware/lcd_screen/rf_receiver.py.
  *
  * Buttons 1-4: PA1-PA4 (pins 6-9), active low (press shorts to GND).
  * RF module:   USART1 TX on PA9 (pin 19) -> module RXD. Transmit only.
  * Heartbeat LED (D4, PA15) is lit while a message is being sent.
  */
#include "main.h"
#include "transmitter.h"
#include <stdio.h>
#include <string.h>

#define RF_BAUD  115200               /* RYLR998 default UART baud rate */
#define RF_DEST  0                    /* LoRa destination address, 0 = broadcast to all */

/* Seat this puck belongs to, 0-7 (puck 0 is Player 1). Change it before flashing
   each puck, or build with -DPUCK_ID=<n>. */
#ifndef PUCK_ID
#define PUCK_ID  0
#endif
#if PUCK_ID < 0 || PUCK_ID > 7
#error "PUCK_ID must be 0-7"
#endif

static const uint16_t button_pins[4] = {GPIO_PIN_1, GPIO_PIN_2, GPIO_PIN_3, GPIO_PIN_4};
static const char *const button_actions[4] = {"CALL", "RAISE", "FOLD", "DEAL"};

/* Buttons as inputs with pull-ups, Heartbeat LED as output (PA9 is set up in RF_Init) */
static void Pins_Init(void)
{
  GPIO_InitTypeDef g = {0};
  __HAL_RCC_GPIOA_CLK_ENABLE();

  g.Pin  = GPIO_PIN_1 | GPIO_PIN_2 | GPIO_PIN_3 | GPIO_PIN_4;
  g.Mode = GPIO_MODE_INPUT;
  g.Pull = GPIO_PULLUP;
  HAL_GPIO_Init(GPIOA, &g);

  g.Pin   = HEARTBEAT_LED_PIN;
  g.Mode  = GPIO_MODE_OUTPUT_PP;
  g.Pull  = GPIO_NOPULL;
  g.Speed = GPIO_SPEED_FREQ_LOW;
  HAL_GPIO_Init(HEARTBEAT_LED_PORT, &g);
}

/* USART1 transmit-only, 8N1, RF_BAUD. Set up directly via registers (UART HAL isn't in this project).
   Only TX is used: PA9 (pin 19) -> module RXD. The board's other RF pin is PA8 (pin 18), which
   has no UART RX function, so the module's replies (+OK / +ERR) are not read. */
static void RF_Init(void)
{
  __HAL_RCC_USART1_CLK_ENABLE();
  USART1->BRR = (HAL_RCC_GetPCLK2Freq() + RF_BAUD / 2) / RF_BAUD;
  USART1->CR1 = USART_CR1_TE | USART_CR1_UE;  /* TX now idles high */

  /* Hand PA9 to USART1 only after it is enabled, so the line goes straight to idle-high.
     Muxing it first lets the pin sit low briefly, which the module can read as a garbage
     byte that corrupts the first AT+SEND after power-up. */
  GPIO_InitTypeDef g = {0};
  g.Pin       = GPIO_PIN_9;
  g.Mode      = GPIO_MODE_AF_PP;
  g.Pull      = GPIO_PULLUP;
  g.Speed     = GPIO_SPEED_FREQ_LOW;
  g.Alternate = GPIO_AF7_USART1;
  HAL_GPIO_Init(GPIOA, &g);
}

/* Send msg over LoRa with the RYLR998 command: AT+SEND=<address>,<length>,<data> */
static void RF_Send(const char *msg)
{
  char cmd[64];
  int n = snprintf(cmd, sizeof cmd, "AT+SEND=%d,%d,%s\r\n", RF_DEST, (int)strlen(msg), msg);

  for (int i = 0; i < n; i++)
  {
    while (!(USART1->ISR & USART_ISR_TXE)) {}
    USART1->TDR = cmd[i];
  }
  while (!(USART1->ISR & USART_ISR_TC)) {}

  /* Give the radio time to finish sending over the air (~200 ms at default
     settings) so a quick second press doesn't arrive while it's still busy */
  HAL_Delay(300);
}

void Transmitter_Run(void)
{
  Pins_Init();
  RF_Init();

  uint8_t was_pressed[4] = {0};
  char msg[16];

  while (1)
  {
    for (int i = 0; i < 4; i++)
    {
      uint8_t pressed = (HAL_GPIO_ReadPin(GPIOA, button_pins[i]) == GPIO_PIN_RESET);

      if (pressed && !was_pressed[i])   /* send once per press */
      {
        snprintf(msg, sizeof msg, "puck%d:%s", PUCK_ID, button_actions[i]);
        HAL_GPIO_WritePin(HEARTBEAT_LED_PORT, HEARTBEAT_LED_PIN, GPIO_PIN_SET);
        RF_Send(msg);
        HAL_GPIO_WritePin(HEARTBEAT_LED_PORT, HEARTBEAT_LED_PIN, GPIO_PIN_RESET);
      }
      was_pressed[i] = pressed;
    }
    HAL_Delay(20);                      /* polling interval doubles as debounce */
  }
}
