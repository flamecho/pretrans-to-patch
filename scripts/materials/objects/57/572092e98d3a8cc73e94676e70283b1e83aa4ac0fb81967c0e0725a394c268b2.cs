using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

public static class DigitFontNative
{
    public static void DecompressLzsFile(string sourcePath, string targetPath)
    {
        byte[] source = File.ReadAllBytes(sourcePath);
        byte[] output = DecompressLzs(source);
        File.WriteAllBytes(targetPath, output);
    }

    public static void CompressLzsFile(string sourcePath, string targetPath)
    {
        byte[] source = File.ReadAllBytes(sourcePath);
        int[] heads = new int[1 << 24];
        for (int index = 0; index < heads.Length; index++)
            heads[index] = -1;
        int[] previous = new int[0x1000];
        byte[] tokens = new byte[16];
        int tokenBytes = 0;
        int tokenCount = 0;
        byte flags = 0;
        int position = 0;

        using (FileStream target = new FileStream(targetPath, FileMode.Create, FileAccess.Write, FileShare.None))
        using (BinaryWriter writer = new BinaryWriter(target))
        {
            writer.Write(source.Length);
            while (position < source.Length)
            {
                int bestLength = 0;
                int bestDistance = 0;
                if (position + 3 <= source.Length)
                {
                    int key = (source[position] << 16) | (source[position + 1] << 8) | source[position + 2];
                    int candidate = heads[key];
                    int attempts = 0;
                    while (candidate >= 0 && position - candidate <= 0x1000 && attempts < 48)
                    {
                        int distance = position - candidate;
                        int length = 3;
                        while (length < 18 && position + length < source.Length && source[position + length] == source[position + length - distance])
                            length++;
                        if (length > bestLength)
                        {
                            bestLength = length;
                            bestDistance = distance;
                            if (length == 18)
                                break;
                        }
                        candidate = previous[candidate & 0xFFF];
                        attempts++;
                    }
                }

                if (bestLength >= 3)
                {
                    int readPosition = (0xFEE + position - bestDistance) & 0xFFF;
                    tokens[tokenBytes++] = (byte)(readPosition & 0xFF);
                    tokens[tokenBytes++] = (byte)(((readPosition >> 4) & 0xF0) | (bestLength - 3));
                }
                else
                {
                    flags |= (byte)(1 << tokenCount);
                    tokens[tokenBytes++] = source[position];
                    bestLength = 1;
                }

                int end = position + bestLength;
                for (int cursor = position; cursor < end && cursor + 3 <= source.Length; cursor++)
                {
                    int key = (source[cursor] << 16) | (source[cursor + 1] << 8) | source[cursor + 2];
                    previous[cursor & 0xFFF] = heads[key];
                    heads[key] = cursor;
                }
                position = end;
                tokenCount++;
                if (tokenCount == 8)
                {
                    writer.Write(flags);
                    writer.Write(tokens, 0, tokenBytes);
                    tokenBytes = 0;
                    tokenCount = 0;
                    flags = 0;
                }
            }
            if (tokenCount > 0)
            {
                writer.Write(flags);
                writer.Write(tokens, 0, tokenBytes);
            }
        }
    }

    public static void RenderAndCompressGlyphs(string fontPath, string fontFamilyName, string manifestPath, string outputPath)
    {
        PrivateFontCollection fonts = new PrivateFontCollection();
        fonts.AddFontFile(fontPath);
        FontFamily family = null;
        foreach (FontFamily candidate in fonts.Families)
        {
            if (String.IsNullOrEmpty(fontFamilyName) || candidate.Name == fontFamilyName)
            {
                family = candidate;
                break;
            }
        }
        if (family == null)
            throw new InvalidDataException("Requested glyph-rendering font family was not loaded: " + fontFamilyName);
        using (FileStream output = new FileStream(outputPath, FileMode.Create, FileAccess.Write, FileShare.None))
        using (BinaryWriter writer = new BinaryWriter(output))
        using (StreamReader manifest = new StreamReader(manifestPath, Encoding.UTF8, true))
        {
            string line;
            while ((line = manifest.ReadLine()) != null)
            {
                if (line.Length == 0)
                    continue;
                string[] fields = line.Split('\t');
                int codepoint = Convert.ToInt32(fields[0], 16);
                int cell = Int32.Parse(fields[1]);
                int emSize = Int32.Parse(fields[2]);
                float strokeSize = Single.Parse(fields[3], System.Globalization.CultureInfo.InvariantCulture);
                Color outlineColor = Color.FromArgb(
                    255,
                    Convert.ToInt32(fields[4].Substring(0, 2), 16),
                    Convert.ToInt32(fields[4].Substring(2, 2), 16),
                    Convert.ToInt32(fields[4].Substring(4, 2), 16));
                string character = Char.ConvertFromUtf32(codepoint);
                byte[] pixels = RenderGlyph(family, character, cell, emSize, strokeSize, outlineColor, FontStyle.Regular);
                byte[] compressed = CompressBc3(pixels, cell);
                writer.Write(compressed);
            }
        }
        fonts.Dispose();
    }

    private static byte[] DecompressLzs(byte[] source)
    {
        if (source.Length < 5)
            throw new InvalidDataException("Truncated LZS input");
        int outputSize = BitConverter.ToInt32(source, 0);
        if (outputSize < 0)
            throw new InvalidDataException("Invalid LZS output size");
        byte[] window = new byte[0x1000];
        byte[] output = new byte[outputSize];
        int writePosition = 0xFEE;
        int inputPosition = 4;
        int outputPosition = 0;
        while (outputPosition < outputSize)
        {
            if (inputPosition >= source.Length)
                throw new InvalidDataException("Truncated LZS flags");
            byte flags = source[inputPosition++];
            for (int bit = 0; bit < 8 && outputPosition < outputSize; bit++)
            {
                if ((flags & (1 << bit)) != 0)
                {
                    if (inputPosition >= source.Length)
                        throw new InvalidDataException("Truncated LZS literal");
                    byte value = source[inputPosition++];
                    output[outputPosition++] = value;
                    window[writePosition] = value;
                    writePosition = (writePosition + 1) & 0xFFF;
                }
                else
                {
                    if (inputPosition + 2 > source.Length)
                        throw new InvalidDataException("Truncated LZS match");
                    int low = source[inputPosition++];
                    int high = source[inputPosition++];
                    int readPosition = low | ((high & 0xF0) << 4);
                    int count = (high & 0x0F) + 3;
                    for (int index = 0; index < count && outputPosition < outputSize; index++)
                    {
                        byte value = window[readPosition];
                        readPosition = (readPosition + 1) & 0xFFF;
                        output[outputPosition++] = value;
                        window[writePosition] = value;
                        writePosition = (writePosition + 1) & 0xFFF;
                    }
                }
            }
        }
        if (inputPosition != source.Length)
            throw new InvalidDataException("Unexpected trailing LZS bytes");
        return output;
    }

    public static void RenderPreviewTiles(string fontPath, string fontFamilyName, string manifestPath, string outputPath)
    {
        PrivateFontCollection fonts = new PrivateFontCollection();
        fonts.AddFontFile(fontPath);
        FontFamily family = null;
        foreach (FontFamily candidate in fonts.Families)
        {
            if (String.IsNullOrEmpty(fontFamilyName) || candidate.Name == fontFamilyName)
            {
                family = candidate;
                break;
            }
        }
        if (family == null)
            throw new InvalidDataException("Requested glyph-rendering font family was not loaded: " + fontFamilyName);
        using (FileStream output = new FileStream(outputPath, FileMode.Create, FileAccess.Write, FileShare.None))
        using (BinaryWriter writer = new BinaryWriter(output))
        using (StreamReader manifest = new StreamReader(manifestPath, Encoding.UTF8, true))
        {
            string line;
            while ((line = manifest.ReadLine()) != null)
            {
                if (line.Length == 0)
                    continue;
                string[] fields = line.Split('\t');
                int codepoint = Convert.ToInt32(fields[0], 16);
                int cell = Int32.Parse(fields[1]);
                int emSize = Int32.Parse(fields[2]);
                float strokeSize = Single.Parse(fields[3], System.Globalization.CultureInfo.InvariantCulture);
                Color outlineColor = Color.FromArgb(255,
                    Convert.ToInt32(fields[4].Substring(0, 2), 16),
                    Convert.ToInt32(fields[4].Substring(2, 2), 16),
                    Convert.ToInt32(fields[4].Substring(4, 2), 16));
                FontStyle style = (FontStyle)Int32.Parse(fields[5]);
                string character = Char.ConvertFromUtf32(codepoint);
                byte[] pixels = RenderGlyph(family, character, cell, emSize, strokeSize, outlineColor, style);
                writer.Write(pixels);
            }
        }
        fonts.Dispose();
    }

    private static byte[] RenderGlyph(
        FontFamily family,
        string character,
        int cell,
        int emSize,
        float strokeSize,
        Color outlineColor,
        FontStyle fontStyle)
    {
        using (Bitmap bitmap = new Bitmap(cell, cell, PixelFormat.Format32bppArgb))
        using (Graphics graphics = Graphics.FromImage(bitmap))
        using (GraphicsPath path = new GraphicsPath())
        {
            graphics.Clear(Color.Transparent);
            graphics.SmoothingMode = SmoothingMode.AntiAlias;
            graphics.PixelOffsetMode = PixelOffsetMode.HighQuality;
            graphics.CompositingQuality = CompositingQuality.HighQuality;
            path.AddString(character, family, (int)fontStyle, emSize, new PointF(0, 0), StringFormat.GenericTypographic);
            RectangleF bounds = path.GetBounds();
            if (bounds.Width > 0 && bounds.Height > 0)
            {
                float x = (cell - bounds.Width) / 2 - bounds.X;
                using (Matrix transform = new Matrix(1, 0, 0, 1, x, 0))
                    path.Transform(transform);
                using (SolidBrush fill = new SolidBrush(Color.White))
                {
                    if (strokeSize > 0)
                    {
                        using (Pen outline = new Pen(outlineColor, strokeSize))
                        {
                            outline.LineJoin = LineJoin.Round;
                            graphics.DrawPath(outline, path);
                        }
                    }
                    graphics.FillPath(fill, path);
                }
            }

            Rectangle rectangle = new Rectangle(0, 0, cell, cell);
            BitmapData data = bitmap.LockBits(rectangle, ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
            byte[] pixels = new byte[cell * cell * 4];
            Marshal.Copy(data.Scan0, pixels, 0, pixels.Length);
            bitmap.UnlockBits(data);
            return pixels;
        }
    }

    private static byte[] CompressBc3(byte[] bgra, int cell)
    {
        byte[] output = new byte[cell * cell];
        int blockIndex = 0;
        for (int blockY = 0; blockY < cell; blockY += 4)
        {
            for (int blockX = 0; blockX < cell; blockX += 4)
            {
                CompressBlock(bgra, cell, blockX, blockY, output, blockIndex * 16);
                blockIndex++;
            }
        }
        return output;
    }

    private static void CompressBlock(byte[] bgra, int cell, int blockX, int blockY, byte[] output, int offset)
    {
        byte[] alpha = new byte[16];
        byte[] red = new byte[16];
        byte[] green = new byte[16];
        byte[] blue = new byte[16];
        int alphaMaximum = 0;
        int alphaMinimum = 255;
        int darkest = Int32.MaxValue;
        int lightest = Int32.MinValue;
        int darkRed = 0, darkGreen = 0, darkBlue = 0;
        int lightRed = 255, lightGreen = 255, lightBlue = 255;
        for (int index = 0; index < 16; index++)
        {
            int x = blockX + index % 4;
            int y = blockY + index / 4;
            int position = (y * cell + x) * 4;
            blue[index] = bgra[position];
            green[index] = bgra[position + 1];
            red[index] = bgra[position + 2];
            alpha[index] = bgra[position + 3];
            alphaMaximum = Math.Max(alphaMaximum, alpha[index]);
            alphaMinimum = Math.Min(alphaMinimum, alpha[index]);
            if (alpha[index] > 16)
            {
                int luminance = red[index] * 299 + green[index] * 587 + blue[index] * 114;
                if (luminance < darkest)
                {
                    darkest = luminance;
                    darkRed = red[index];
                    darkGreen = green[index];
                    darkBlue = blue[index];
                }
                if (luminance > lightest)
                {
                    lightest = luminance;
                    lightRed = red[index];
                    lightGreen = green[index];
                    lightBlue = blue[index];
                }
            }
        }

        int alpha0 = alphaMaximum;
        int alpha1 = alphaMinimum;
        if (alpha0 <= alpha1)
        {
            alpha0 = alphaMaximum;
            alpha1 = alphaMaximum == 0 ? 1 : 0;
        }
        byte[] alphaPalette = BuildAlphaPalette(alpha0, alpha1);
        long alphaBits = 0;
        for (int index = 0; index < 16; index++)
        {
            int nearest = 0;
            int bestDistance = Int32.MaxValue;
            for (int candidate = 0; candidate < 8; candidate++)
            {
                int distance = Math.Abs(alpha[index] - alphaPalette[candidate]);
                if (distance < bestDistance)
                {
                    bestDistance = distance;
                    nearest = candidate;
                }
            }
            alphaBits |= ((long)nearest & 7L) << (index * 3);
        }
        output[offset] = (byte)alpha0;
        output[offset + 1] = (byte)alpha1;
        for (int byteIndex = 0; byteIndex < 6; byteIndex++)
            output[offset + 2 + byteIndex] = (byte)(alphaBits >> (byteIndex * 8));

        if (darkest == Int32.MaxValue)
        {
            darkRed = darkGreen = darkBlue = 0;
            lightRed = lightGreen = lightBlue = 0;
        }
        ushort color0 = Pack565(lightRed, lightGreen, lightBlue);
        ushort color1 = Pack565(darkRed, darkGreen, darkBlue);
        if (color0 <= color1)
        {
            if (color1 < UInt16.MaxValue)
                color0 = (ushort)(color1 + 1);
            else
                color1 = (ushort)(color0 - 1);
        }
        Color[] palette = BuildColorPalette(color0, color1);
        uint colorBits = 0;
        for (int index = 0; index < 16; index++)
        {
            int nearest = 0;
            long bestDistance = Int64.MaxValue;
            for (int candidate = 0; candidate < 4; candidate++)
            {
                long dr = red[index] - palette[candidate].R;
                long dg = green[index] - palette[candidate].G;
                long db = blue[index] - palette[candidate].B;
                long distance = dr * dr + dg * dg + db * db;
                if (distance < bestDistance)
                {
                    bestDistance = distance;
                    nearest = candidate;
                }
            }
            colorBits |= (uint)nearest << (index * 2);
        }
        output[offset + 8] = (byte)color0;
        output[offset + 9] = (byte)(color0 >> 8);
        output[offset + 10] = (byte)color1;
        output[offset + 11] = (byte)(color1 >> 8);
        output[offset + 12] = (byte)colorBits;
        output[offset + 13] = (byte)(colorBits >> 8);
        output[offset + 14] = (byte)(colorBits >> 16);
        output[offset + 15] = (byte)(colorBits >> 24);
    }

    private static byte[] BuildAlphaPalette(int alpha0, int alpha1)
    {
        byte[] palette = new byte[8];
        palette[0] = (byte)alpha0;
        palette[1] = (byte)alpha1;
        if (alpha0 > alpha1)
        {
            for (int index = 1; index < 7; index++)
                palette[index + 1] = (byte)(((7 - index) * alpha0 + index * alpha1) / 7);
        }
        else
        {
            for (int index = 1; index < 5; index++)
                palette[index + 1] = (byte)(((5 - index) * alpha0 + index * alpha1) / 5);
            palette[6] = 0;
            palette[7] = 255;
        }
        return palette;
    }

    private static ushort Pack565(int red, int green, int blue)
    {
        return (ushort)(((red * 31 + 127) / 255 << 11) | ((green * 63 + 127) / 255 << 5) | ((blue * 31 + 127) / 255));
    }

    private static Color[] BuildColorPalette(ushort color0, ushort color1)
    {
        Color first = Unpack565(color0);
        Color second = Unpack565(color1);
        return new Color[]
        {
            first,
            second,
            Color.FromArgb((2 * first.R + second.R) / 3, (2 * first.G + second.G) / 3, (2 * first.B + second.B) / 3),
            Color.FromArgb((first.R + 2 * second.R) / 3, (first.G + 2 * second.G) / 3, (first.B + 2 * second.B) / 3)
        };
    }

    private static Color Unpack565(ushort color)
    {
        int red = (color >> 11) & 31;
        int green = (color >> 5) & 63;
        int blue = color & 31;
        return Color.FromArgb((red << 3) | (red >> 2), (green << 2) | (green >> 4), (blue << 3) | (blue >> 2));
    }
}
