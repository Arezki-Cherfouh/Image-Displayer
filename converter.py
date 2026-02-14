from PIL import Image
import sys
import os
import argparse
try:
    import pyperclip
    CLIPBOARD_AVAILABLE = True
except ImportError:
    CLIPBOARD_AVAILABLE = False
    print("Note: pyperclip not installed. Clipboard copy disabled.")
    print("Install with: pip install pyperclip")

def image_to_bitmap(image_path, width=None, height=None, threshold=128, use_dithering=True, 
                    max_width=128, max_height=64):
    """
    Convert an image to a monochrome bitmap array for OLED displays.
    
    Args:
        image_path: Path to the input image
        width: Target width in pixels (None = auto-calculate from aspect ratio)
        height: Target height in pixels (None = auto-calculate from aspect ratio)
        threshold: Brightness threshold for non-dithered conversion (0-255)
        use_dithering: Use Floyd-Steinberg dithering for better quality
        max_width: Maximum width for auto-sizing (default: 128)
        max_height: Maximum height for auto-sizing (default: 64)
    
    Returns:
        tuple: (bitmap_bytes, actual_width, actual_height)
    """
    # Load image
    try:
        img = Image.open(image_path)
    except Exception as e:
        print(f"Error loading image: {e}")
        sys.exit(1)
    
    # Convert to grayscale
    img_gray = img.convert('L')
    
    # Smart sizing: if width or height not specified, calculate best fit
    orig_width, orig_height = img_gray.size
    
    if width is None and height is None:
        # Calculate aspect ratio and fit to display
        aspect_ratio = orig_width / orig_height
        display_ratio = max_width / max_height
        
        if aspect_ratio > display_ratio:
            # Image is wider than display ratio - fit to width
            width = max_width
            height = int(max_width / aspect_ratio)
            # Round to nearest multiple of 8 for cleaner bitmap
            height = (height // 8) * 8
            if height == 0:
                height = 8
        else:
            # Image is taller than display ratio - fit to height
            height = max_height
            width = int(max_height * aspect_ratio)
            # Round to nearest multiple of 8 for cleaner bitmap
            width = (width // 8) * 8
            if width == 0:
                width = 8
        
        print(f"Smart sizing: Original {orig_width}x{orig_height} → Target {width}x{height}")
        print(f"Aspect ratio preserved: {aspect_ratio:.2f}")
    elif width is None:
        # Height specified, calculate width from aspect ratio
        width = int(height * (orig_width / orig_height))
        width = (width // 8) * 8
        if width == 0:
            width = 8
    elif height is None:
        # Width specified, calculate height from aspect ratio
        height = int(width * (orig_height / orig_width))
        height = (height // 8) * 8
        if height == 0:
            height = 8
    
    # Resize to target dimensions
    img_resized = img_gray.resize((width, height), Image.Resampling.LANCZOS)
    
    # Convert to monochrome
    if use_dithering:
        # Use Floyd-Steinberg dithering for better detail preservation
        img_bw = img_resized.convert('1', dither=Image.Dither.FLOYDSTEINBERG)
    else:
        # Use threshold method
        img_bw = img_resized.point(lambda x: 255 if x > threshold else 0, mode='1')
    
    # Convert to numpy-like pixel array
    pixels = list(img_bw.getdata())
    actual_width, actual_height = img_bw.size
    
    # Convert to bitmap bytes (8 pixels per byte, horizontal packing)
    bitmap_bytes = []
    for y in range(actual_height):
        for x in range(0, actual_width, 8):
            byte_val = 0
            for bit in range(8):
                pixel_x = x + bit
                if pixel_x < actual_width:
                    pixel_index = y * actual_width + pixel_x
                    # White pixel = 1, Black pixel = 0
                    if pixels[pixel_index]:
                        byte_val |= (1 << (7 - bit))
            bitmap_bytes.append(byte_val)
    
    return bitmap_bytes, actual_width, actual_height

def format_c_array(bitmap_bytes, width, height, array_name="bitmap"):
    """Format bitmap bytes as C-style array declaration."""
    output = []
    output.append(f"// {width}x{height} bitmap")
    output.append(f"const unsigned char {array_name}[] PROGMEM = {{")
    
    # Format in rows of 16 bytes for readability
    for i in range(0, len(bitmap_bytes), 16):
        chunk = bitmap_bytes[i:i+16]
        hex_str = ', '.join(f'0x{b:02x}' for b in chunk)
        if i + 16 < len(bitmap_bytes):
            output.append(f"  {hex_str},")
        else:
            output.append(f"  {hex_str}")
    
    output.append("};")
    output.append(f"// Width: {width}, Height: {height}, Bytes: {len(bitmap_bytes)}")
    
    return '\n'.join(output)

def generate_arduino_code(bitmap_bytes, width, height, array_name="image_bmp"):
    """Generate complete Arduino sketch."""
    bitmap_array = format_c_array(bitmap_bytes, width, height, array_name)
    
    # Calculate center position
    center_x = max(0, (128 - width) // 2)
    center_y = max(0, (64 - height) // 2)
    
    arduino_code = f"""#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define OLED_RESET -1
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);

{bitmap_array}

void setup() {{
  if(!display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {{ 
    for(;;);
  }}

  display.clearDisplay();
  display.drawBitmap({center_x}, {center_y}, {array_name}, {width}, {height}, WHITE);
  display.display(); 
}}

void loop() {{
  // Static image display
}}"""
    
    return arduino_code

def main():
    parser = argparse.ArgumentParser(
        description='Convert images to OLED bitmap arrays',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s image.png                          # Auto-fit with aspect ratio preserved
  %(prog)s image.jpg -w 128                   # Specify width, auto-calculate height
  %(prog)s image.jpg -H 64                    # Specify height, auto-calculate width
  %(prog)s image.jpg -w 128 -H 64             # Force exact dimensions
  %(prog)s image.png --no-dither              # Disable dithering
  %(prog)s image.png -t 150                   # Custom threshold (no dithering)
  %(prog)s image.png -o output.ino            # Save to file
  %(prog)s image.png --array-only             # Print only the bitmap array
  %(prog)s image.png --max-width 256 --max-height 128  # Larger display
        """
    )
    
    parser.add_argument('image', help='Input image file')
    parser.add_argument('-w', '--width', type=int, default=None, 
                       help='Target width in pixels (default: auto-fit maintaining aspect ratio)')
    parser.add_argument('-H', '--height', type=int, default=None,
                       help='Target height in pixels (default: auto-fit maintaining aspect ratio)')
    parser.add_argument('--max-width', type=int, default=128,
                       help='Maximum width for auto-sizing (default: 128)')
    parser.add_argument('--max-height', type=int, default=64,
                       help='Maximum height for auto-sizing (default: 64)')
    parser.add_argument('-t', '--threshold', type=int, default=128,
                       help='Brightness threshold 0-255 (default: 128, only for no-dither mode)')
    parser.add_argument('--no-dither', action='store_true',
                       help='Disable Floyd-Steinberg dithering')
    parser.add_argument('-n', '--name', default='image_bmp',
                       help='Array name (default: image_bmp)')
    parser.add_argument('-o', '--output', help='Output file (if not specified, prints to console)')
    parser.add_argument('--array-only', action='store_true',
                       help='Output only the bitmap array, not full Arduino code')
    parser.add_argument('--no-clipboard', action='store_true',
                       help='Disable clipboard copy')
    
    args = parser.parse_args()
    
    # Validate image exists
    if not os.path.exists(args.image):
        print(f"Error: Image file '{args.image}' not found")
        sys.exit(1)
    
    # Convert image
    print(f"Converting {args.image}...")
    if args.width is not None or args.height is not None:
        if args.width:
            print(f"Target width: {args.width}")
        if args.height:
            print(f"Target height: {args.height}")
    else:
        print(f"Auto-sizing to fit {args.max_width}x{args.max_height} display")
    print(f"Dithering: {'Enabled' if not args.no_dither else 'Disabled'}")
    
    bitmap_bytes, width, height = image_to_bitmap(
        args.image,
        width=args.width,
        height=args.height,
        threshold=args.threshold,
        use_dithering=not args.no_dither,
        max_width=args.max_width,
        max_height=args.max_height
    )
    
    print(f"Actual size: {width}x{height}")
    print(f"Total bytes: {len(bitmap_bytes)}")
    print()
    
    # Generate output
    if args.array_only:
        output_text = format_c_array(bitmap_bytes, width, height, args.name)
    else:
        output_text = generate_arduino_code(bitmap_bytes, width, height, args.name)
    
    # Print to console
    print(output_text)
    print()
    
    # Copy to clipboard
    if CLIPBOARD_AVAILABLE and not args.no_clipboard:
        try:
            pyperclip.copy(output_text)
            print("✓ Copied to clipboard!")
        except Exception as e:
            print(f"Note: Could not copy to clipboard: {e}")
    
    # Save to file if specified
    if args.output:
        try:
            with open(args.output, 'w') as f:
                f.write(output_text)
            print(f"✓ Saved to {args.output}")
        except Exception as e:
            print(f"Error saving file: {e}")
            sys.exit(1)

if __name__ == '__main__':
    main()






# from PIL import Image
# import sys
# import os
# import argparse
# try:
#     import pyperclip
#     CLIPBOARD_AVAILABLE = True
# except ImportError:
#     CLIPBOARD_AVAILABLE = False
#     print("Note: pyperclip not installed. Clipboard copy disabled.")
#     print("Install with: pip install pyperclip")

# def image_to_bitmap(image_path, width=128, height=64, threshold=128, use_dithering=True):
#     """
#     Convert an image to a monochrome bitmap array for OLED displays.
    
#     Args:
#         image_path: Path to the input image
#         width: Target width in pixels (default: 128 for SSD1306)
#         height: Target height in pixels (default: 64 for SSD1306)
#         threshold: Brightness threshold for non-dithered conversion (0-255)
#         use_dithering: Use Floyd-Steinberg dithering for better quality
    
#     Returns:
#         tuple: (bitmap_bytes, actual_width, actual_height)
#     """
#     # Load image
#     try:
#         img = Image.open(image_path)
#     except Exception as e:
#         print(f"Error loading image: {e}")
#         sys.exit(1)
    
#     # Convert to grayscale
#     img_gray = img.convert('L')
    
#     # Resize to target dimensions
#     img_resized = img_gray.resize((width, height), Image.Resampling.LANCZOS)
    
#     # Convert to monochrome
#     if use_dithering:
#         # Use Floyd-Steinberg dithering for better detail preservation
#         img_bw = img_resized.convert('1', dither=Image.Dither.FLOYDSTEINBERG)
#     else:
#         # Use threshold method
#         img_bw = img_resized.point(lambda x: 255 if x > threshold else 0, mode='1')
    
#     # Convert to numpy-like pixel array
#     pixels = list(img_bw.getdata())
#     actual_width, actual_height = img_bw.size
    
#     # Convert to bitmap bytes (8 pixels per byte, horizontal packing)
#     bitmap_bytes = []
#     for y in range(actual_height):
#         for x in range(0, actual_width, 8):
#             byte_val = 0
#             for bit in range(8):
#                 pixel_x = x + bit
#                 if pixel_x < actual_width:
#                     pixel_index = y * actual_width + pixel_x
#                     # White pixel = 1, Black pixel = 0
#                     if pixels[pixel_index]:
#                         byte_val |= (1 << (7 - bit))
#             bitmap_bytes.append(byte_val)
    
#     return bitmap_bytes, actual_width, actual_height

# def format_c_array(bitmap_bytes, width, height, array_name="bitmap"):
#     """Format bitmap bytes as C-style array declaration."""
#     output = []
#     output.append(f"// {width}x{height} bitmap")
#     output.append(f"const unsigned char {array_name}[] PROGMEM = {{")
    
#     # Format in rows of 16 bytes for readability
#     for i in range(0, len(bitmap_bytes), 16):
#         chunk = bitmap_bytes[i:i+16]
#         hex_str = ', '.join(f'0x{b:02x}' for b in chunk)
#         if i + 16 < len(bitmap_bytes):
#             output.append(f"  {hex_str},")
#         else:
#             output.append(f"  {hex_str}")
    
#     output.append("};")
#     output.append(f"// Width: {width}, Height: {height}, Bytes: {len(bitmap_bytes)}")
    
#     return '\n'.join(output)

# def generate_arduino_code(bitmap_bytes, width, height, array_name="image_bmp"):
#     """Generate complete Arduino sketch."""
#     bitmap_array = format_c_array(bitmap_bytes, width, height, array_name)
    
#     # Calculate center position
#     center_x = max(0, (128 - width) // 2)
#     center_y = max(0, (64 - height) // 2)
    
#     arduino_code = f"""#include <Wire.h>
# #include <Adafruit_GFX.h>
# #include <Adafruit_SSD1306.h>

# #define SCREEN_WIDTH 128
# #define SCREEN_HEIGHT 64
# #define OLED_RESET -1
# Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);

# {bitmap_array}

# void setup() {{
#   if(!display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {{ 
#     for(;;);
#   }}

#   display.clearDisplay();
#   display.drawBitmap({center_x}, {center_y}, {array_name}, {width}, {height}, WHITE);
#   display.display(); 
# }}

# void loop() {{
#   // Static image display
# }}"""
    
#     return arduino_code

# def main():
#     parser = argparse.ArgumentParser(
#         description='Convert images to OLED bitmap arrays',
#         formatter_class=argparse.RawDescriptionHelpFormatter,
#         epilog="""
# Examples:
#   %(prog)s image.png                          # Convert with default settings
#   %(prog)s image.jpg -w 128 -H 64            # Specify dimensions
#   %(prog)s image.png --no-dither             # Disable dithering
#   %(prog)s image.png -t 150                  # Custom threshold (no dithering)
#   %(prog)s image.png -o output.ino           # Save to file
#   %(prog)s image.png --array-only            # Print only the bitmap array
#         """
#     )
    
#     parser.add_argument('image', help='Input image file')
#     parser.add_argument('-w', '--width', type=int, default=128, 
#                        help='Target width in pixels (default: 128)')
#     parser.add_argument('-H', '--height', type=int, default=64,
#                        help='Target height in pixels (default: 64)')
#     parser.add_argument('-t', '--threshold', type=int, default=128,
#                        help='Brightness threshold 0-255 (default: 128, only for no-dither mode)')
#     parser.add_argument('--no-dither', action='store_true',
#                        help='Disable Floyd-Steinberg dithering')
#     parser.add_argument('-n', '--name', default='image_bmp',
#                        help='Array name (default: image_bmp)')
#     parser.add_argument('-o', '--output', help='Output file (if not specified, prints to console)')
#     parser.add_argument('--array-only', action='store_true',
#                        help='Output only the bitmap array, not full Arduino code')
#     parser.add_argument('--no-clipboard', action='store_true',
#                        help='Disable clipboard copy')
    
#     args = parser.parse_args()
    
#     # Validate image exists
#     if not os.path.exists(args.image):
#         print(f"Error: Image file '{args.image}' not found")
#         sys.exit(1)
    
#     # Convert image
#     print(f"Converting {args.image}...")
#     print(f"Target size: {args.width}x{args.height}")
#     print(f"Dithering: {'Enabled' if not args.no_dither else 'Disabled'}")
    
#     bitmap_bytes, width, height = image_to_bitmap(
#         args.image,
#         width=args.width,
#         height=args.height,
#         threshold=args.threshold,
#         use_dithering=not args.no_dither
#     )
    
#     print(f"Actual size: {width}x{height}")
#     print(f"Total bytes: {len(bitmap_bytes)}")
#     print()
    
#     # Generate output
#     if args.array_only:
#         output_text = format_c_array(bitmap_bytes, width, height, args.name)
#     else:
#         output_text = generate_arduino_code(bitmap_bytes, width, height, args.name)
    
#     # Print to console
#     print(output_text)
#     print()
    
#     # Copy to clipboard
#     if CLIPBOARD_AVAILABLE and not args.no_clipboard:
#         try:
#             pyperclip.copy(output_text)
#             print("✓ Copied to clipboard!")
#         except Exception as e:
#             print(f"Note: Could not copy to clipboard: {e}")
    
#     # Save to file if specified
#     if args.output:
#         try:
#             with open(args.output, 'w') as f:
#                 f.write(output_text)
#             print(f"✓ Saved to {args.output}")
#         except Exception as e:
#             print(f"Error saving file: {e}")
#             sys.exit(1)

# if __name__ == '__main__':
#     main()