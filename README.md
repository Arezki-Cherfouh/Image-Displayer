# Image to OLED Bitmap Converter for Arduino

A powerful Python utility that converts images to monochrome bitmap arrays compatible with SSD1306 OLED displays. Perfect for displaying custom graphics, logos, and images on Arduino-based OLED projects.

## Features

- **Smart Auto-Sizing**: Automatically resizes images to fit your display while preserving aspect ratio
- **Multiple Conversion Methods**:
  - Floyd-Steinberg dithering for superior image quality
  - Threshold-based conversion for simple binary images
- **Flexible Output Options**:
  - Complete Arduino sketch with display initialization
  - C-style bitmap array only
  - Direct clipboard copy
  - File export
- **Configurable Parameters**:
  - Custom width/height constraints
  - Adjustable brightness threshold
  - Configurable maximum display dimensions
- **Sample Included**: Demonstrates conversion of a 120x64 bitmap pattern

## Requirements

```bash
pip install pillow pyperclip
```

## Usage

### Basic Conversion

```bash
# Auto-size to fit 128x64 display (default)
python image2oled.py image.jpg

# Specify exact dimensions
python image2oled.py image.png -w 128 -H 64

# Auto-calculate height from width
python image2oled.py image.gif -w 128

# Disable dithering
python image2oled.py image.bmp --no-dither

# Save to file
python image2oled.py image.jpg -o display_image.ino
```

### Command Line Options

```
positional arguments:
  image                 Input image file

optional arguments:
  -w, --width           Target width (auto-calculated if omitted)
  -H, --height          Target height (auto-calculated if omitted)
  --max-width           Maximum width for auto-sizing (default: 128)
  --max-height          Maximum height for auto-sizing (default: 64)
  -t, --threshold       Brightness threshold 0-255 (default: 128)
  --no-dither          Disable Floyd-Steinberg dithering
  -n, --name            Array name (default: image_bmp)
  -o, --output          Output file name
  --array-only          Output only bitmap array, not full Arduino code
  --no-clipboard       Disable clipboard copy
```

## Examples

### Example 1: Basic Image Conversion

```bash
python image2oled.py logo.png
```

Output: Complete Arduino sketch with centered image

### Example 2: Custom Display Size

```bash
python image2oled.py photo.jpg --max-width 256 --max-height 128
```

For larger displays like 256x128 OLED screens

### Example 3: High Contrast Images

```bash
python image2oled.py text.png --no-dither -t 200
```

Better for text or line art where dithering isn't needed

## Arduino Integration

### Hardware Setup

```cpp
// Connect SSD1306 OLED:
// VCC → 3.3V or 5V
// GND → GND
// SCL → A5 (Uno) / D21 (Mega) / D22 (Due)
// SDA → A4 (Uno) / D20 (Mega) / D21 (Due)
```

### Required Libraries

- Adafruit GFX Library
- Adafruit SSD1306 Library
- Wire Library (built-in)

Install via Arduino Library Manager or:

```bash
# In Arduino IDE:
Sketch → Include Library → Manage Libraries
Search and install "Adafruit SSD1306" and "Adafruit GFX"
```

### Generated Code Structure

The tool generates complete Arduino sketches:

```cpp
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
Adafruit_SSD1306 display(...);

// Generated bitmap array
const unsigned char image_bmp[] PROGMEM = {
  // ... bitmap data ...
};

void setup() {
  display.begin(SSD1306_SWITCHCAPVCC, 0x3C);
  display.clearDisplay();
  display.drawBitmap(x, y, image_bmp, width, height, WHITE);
  display.display();
}

void loop() {
  // Add animation or interaction here
}
```

## Sample Conversion

The repository includes a sample conversion of a complex pattern:

- **Dimensions**: 120x64 pixels
- **Bytes**: 960 bytes of PROGMEM data
- **Placement**: Centered at (4,0) on 128x64 display
- **Visual Pattern**: Complex geometric/textured design

## Tips & Tricks

### Image Preparation

- Use high-contrast images for best results
- Simplify complex images before conversion
- Consider your display's resolution
- Test with dithering enabled/disabled

### Performance Optimization

- Store bitmaps in PROGMEM to save RAM
- Use smaller images for faster rendering
- Combine multiple bitmaps for animations

### Advanced Usage

```python
# Programmatic usage in Python scripts
from image2oled import image_to_bitmap, generate_arduino_code

bitmap, width, height = image_to_bitmap(
    "image.png",
    max_width=128,
    max_height=64,
    use_dithering=True
)

arduino_code = generate_arduino_code(
    bitmap, width, height, "my_image"
)
```

## Troubleshooting

| Issue               | Solution                                  |
| ------------------- | ----------------------------------------- |
| Image too large     | Reduce max-width/max-height or pre-resize |
| Poor quality        | Enable dithering or adjust threshold      |
| Display not working | Check I2C address (0x3C or 0x3D)          |
| Memory issues       | Store bitmap in PROGMEM                   |
| Wrong colors        | Ensure image is converted to monochrome   |

## Applications

- **Logo Display**: Show custom logos on boot
- **Game Graphics**: Create sprites for OLED games
- **Data Visualization**: Display graphs and charts
- **User Interfaces**: Create custom menu icons
- **Art Projects**: Show digital art on small displays

## License

Open source - feel free to modify and distribute for personal and commercial projects.

## Contributing

Contributions welcome! Areas for improvement:

- Support for additional display types
- Animation sequence generation
- GUI interface
- Batch processing
- More dithering algorithms
