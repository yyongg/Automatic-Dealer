/**
  * @file    led_blink.c
  * @brief   PCB test: blinks every MCU-controlled LED on the puck.
  *
  * Repeating pattern, STEP_MS per step:
  *   1. Heartbeat (D4) only
  *   2. Error (D5) only
  *   3. both on
  *   4. both off
  * Each LED lighting on its own confirms its pin, LED and resistor. If both
  * light together in steps 1 or 2, the two LED traces are shorted.
  * D3 (green) is the power LED and should stay on the whole time.
  */
#include "main.h"
#include "led_blink.h"

#define STEP_MS  300

static void LedBlink_PinsInit(void)
{
  GPIO_InitTypeDef g = {0};
  __HAL_RCC_GPIOA_CLK_ENABLE();
  __HAL_RCC_GPIOB_CLK_ENABLE();

  /* Start with both LEDs off */
  HAL_GPIO_WritePin(HEARTBEAT_LED_PORT, HEARTBEAT_LED_PIN, GPIO_PIN_RESET);
  HAL_GPIO_WritePin(ERROR_LED_PORT, ERROR_LED_PIN, GPIO_PIN_RESET);

  g.Mode  = GPIO_MODE_OUTPUT_PP;
  g.Pull  = GPIO_NOPULL;
  g.Speed = GPIO_SPEED_FREQ_LOW;

  g.Pin = HEARTBEAT_LED_PIN;
  HAL_GPIO_Init(HEARTBEAT_LED_PORT, &g);

  g.Pin = ERROR_LED_PIN;   /* PB3 defaults to JTDO/SWO; SWD only needs PA13/PA14 */
  HAL_GPIO_Init(ERROR_LED_PORT, &g);
}

static void LedBlink_Set(GPIO_PinState heartbeat, GPIO_PinState error)
{
  HAL_GPIO_WritePin(HEARTBEAT_LED_PORT, HEARTBEAT_LED_PIN, heartbeat);
  HAL_GPIO_WritePin(ERROR_LED_PORT, ERROR_LED_PIN, error);
  HAL_Delay(STEP_MS);
}

void LedBlink_Run(void)
{
  LedBlink_PinsInit();

  while (1)
  {
    LedBlink_Set(GPIO_PIN_SET,   GPIO_PIN_RESET);   /* heartbeat only */
    LedBlink_Set(GPIO_PIN_RESET, GPIO_PIN_SET);     /* error only */
    LedBlink_Set(GPIO_PIN_SET,   GPIO_PIN_SET);     /* both */
    LedBlink_Set(GPIO_PIN_RESET, GPIO_PIN_RESET);   /* none */
  }
}
