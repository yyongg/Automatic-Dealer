/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : main.c
  * @brief          : Main program body
  ******************************************************************************
  * @attention
  *
  * Copyright (c) 2026 STMicroelectronics.
  * All rights reserved.
  *
  * This software is licensed under terms that can be found in the LICENSE file
  * in the root directory of this software component.
  * If no LICENSE file comes with this software, it is provided AS-IS.
  *
  ******************************************************************************
  */
/* USER CODE END Header */
/* Includes ------------------------------------------------------------------*/
#include "main.h"

/* Private includes ----------------------------------------------------------*/
/* USER CODE BEGIN Includes */
#include <stdio.h>
#include <string.h>
/* USER CODE END Includes */

/* Private typedef -----------------------------------------------------------*/
/* USER CODE BEGIN PTD */

/* USER CODE END PTD */

/* Private define ------------------------------------------------------------*/
/* USER CODE BEGIN PD */
#define RF_BAUD  115200               /* RYLR998 default UART baud rate */
#define RF_DEST  0                    /* LoRa destination address, 0 = broadcast to all */
#define LED_PIN  GPIO_PIN_15          /* PA15 = "Heartbeat" LED (pin 25) */
/* USER CODE END PD */

/* Private macro -------------------------------------------------------------*/
/* USER CODE BEGIN PM */

/* USER CODE END PM */

/* Private variables ---------------------------------------------------------*/

/* USER CODE BEGIN PV */
/* Buttons 1-4 on PA1-PA4 (pins 6-9), active low (press shorts to GND) */
static const uint16_t button_pins[4] = {GPIO_PIN_1, GPIO_PIN_2, GPIO_PIN_3, GPIO_PIN_4};
/* USER CODE END PV */

/* Private function prototypes -----------------------------------------------*/
void SystemClock_Config(void);
/* USER CODE BEGIN PFP */
static void Pins_Init(void);
static void RF_Init(void);
static void RF_Send(const char *msg);
/* USER CODE END PFP */

/* Private user code ---------------------------------------------------------*/
/* USER CODE BEGIN 0 */

/* USER CODE END 0 */

/**
  * @brief  The application entry point.
  * @retval int
  */
int main(void)
{

  /* USER CODE BEGIN 1 */

  /* USER CODE END 1 */

  /* MCU Configuration--------------------------------------------------------*/

  /* Reset of all peripherals, Initializes the Flash interface and the Systick. */
  HAL_Init();

  /* USER CODE BEGIN Init */

  /* USER CODE END Init */

  /* Configure the system clock */
  SystemClock_Config();

  /* USER CODE BEGIN SysInit */

  /* USER CODE END SysInit */

  /* Initialize all configured peripherals */
  /* USER CODE BEGIN 2 */
  Pins_Init();
  RF_Init();

  uint8_t was_pressed[4] = {0};
  char msg[] = "button X pressed";
  /* USER CODE END 2 */

  /* Infinite loop */
  /* USER CODE BEGIN WHILE */
  while (1)
  {
    for (int i = 0; i < 4; i++)
    {
      uint8_t pressed = (HAL_GPIO_ReadPin(GPIOA, button_pins[i]) == GPIO_PIN_RESET);

      if (pressed && !was_pressed[i])   /* send once per press */
      {
        msg[7] = '1' + i;
        HAL_GPIO_WritePin(GPIOA, LED_PIN, GPIO_PIN_SET);
        RF_Send(msg);
        HAL_GPIO_WritePin(GPIOA, LED_PIN, GPIO_PIN_RESET);
      }
      was_pressed[i] = pressed;
    }
    HAL_Delay(20);                      /* polling interval doubles as debounce */
    /* USER CODE END WHILE */

    /* USER CODE BEGIN 3 */
  }
  /* USER CODE END 3 */
}

/**
  * @brief System Clock Configuration
  * @retval None
  */
void SystemClock_Config(void)
{
  RCC_OscInitTypeDef RCC_OscInitStruct = {0};
  RCC_ClkInitTypeDef RCC_ClkInitStruct = {0};

  /** Configure the main internal regulator output voltage
  */
  HAL_PWREx_ControlVoltageScaling(PWR_REGULATOR_VOLTAGE_SCALE1);

  /** Initializes the RCC Oscillators according to the specified parameters
  * in the RCC_OscInitTypeDef structure.
  */
  RCC_OscInitStruct.OscillatorType = RCC_OSCILLATORTYPE_HSI;
  RCC_OscInitStruct.HSIState = RCC_HSI_ON;
  RCC_OscInitStruct.HSICalibrationValue = RCC_HSICALIBRATION_DEFAULT;
  RCC_OscInitStruct.PLL.PLLState = RCC_PLL_NONE;
  if (HAL_RCC_OscConfig(&RCC_OscInitStruct) != HAL_OK)
  {
    Error_Handler();
  }

  /** Initializes the CPU, AHB and APB buses clocks
  */
  RCC_ClkInitStruct.ClockType = RCC_CLOCKTYPE_HCLK|RCC_CLOCKTYPE_SYSCLK
                              |RCC_CLOCKTYPE_PCLK1|RCC_CLOCKTYPE_PCLK2;
  RCC_ClkInitStruct.SYSCLKSource = RCC_SYSCLKSOURCE_HSI;
  RCC_ClkInitStruct.AHBCLKDivider = RCC_SYSCLK_DIV1;
  RCC_ClkInitStruct.APB1CLKDivider = RCC_HCLK_DIV1;
  RCC_ClkInitStruct.APB2CLKDivider = RCC_HCLK_DIV1;

  if (HAL_RCC_ClockConfig(&RCC_ClkInitStruct, FLASH_LATENCY_0) != HAL_OK)
  {
    Error_Handler();
  }
}

/* USER CODE BEGIN 4 */
/* Buttons as inputs with pull-ups, Heartbeat LED as output (PA9 is set up in RF_Init) */
static void Pins_Init(void)
{
  GPIO_InitTypeDef g = {0};
  __HAL_RCC_GPIOA_CLK_ENABLE();

  g.Pin  = GPIO_PIN_1 | GPIO_PIN_2 | GPIO_PIN_3 | GPIO_PIN_4;
  g.Mode = GPIO_MODE_INPUT;
  g.Pull = GPIO_PULLUP;
  HAL_GPIO_Init(GPIOA, &g);

  g.Pin   = LED_PIN;
  g.Mode  = GPIO_MODE_OUTPUT_PP;
  g.Pull  = GPIO_NOPULL;
  g.Speed = GPIO_SPEED_FREQ_LOW;
  HAL_GPIO_Init(GPIOA, &g);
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
/* USER CODE END 4 */

/**
  * @brief  This function is executed in case of error occurrence.
  * @retval None
  */
void Error_Handler(void)
{
  /* USER CODE BEGIN Error_Handler_Debug */
  /* User can add his own implementation to report the HAL error return state */
  __disable_irq();
  while (1)
  {
  }
  /* USER CODE END Error_Handler_Debug */
}
#ifdef USE_FULL_ASSERT
/**
  * @brief  Reports the name of the source file and the source line number
  *         where the assert_param error has occurred.
  * @param  file: pointer to the source file name
  * @param  line: assert_param error line source number
  * @retval None
  */
void assert_failed(uint8_t *file, uint32_t line)
{
  /* USER CODE BEGIN 6 */
  /* User can add his own implementation to report the file name and line number,
     ex: printf("Wrong parameters value: file %s on line %d\r\n", file, line) */
  /* USER CODE END 6 */
}
#endif /* USE_FULL_ASSERT */
