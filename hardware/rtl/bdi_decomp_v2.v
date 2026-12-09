// BDI (Base-Delta-Immediate) decompressor for one 64-byte line, v2
// (area-optimised). Same interface, encodings and payload layout as v1:
//   0 = all zeros, 1 = repeated 8-byte value,
//   2 = B8D1, 3 = B8D2, 4 = B8D4, 5 = B4D1, 6 = B4D2, 7 = B2D1, 15 = uncompressed.
// mask[i] = 1 -> element i = base + delta,  mask[i] = 0 -> element i = 0 + delta.
//
// v1 computes every encoding with its own adders (3072 adder bits) and picks
// one result with a wide multiplexer. v2 shares ONE segmented 512-bit adder:
//   line = A + B, where A holds the (masked) base copied into every element and
//   B holds the sign-extended deltas. Zeros, repeated values and uncompressed
//   lines also go through the adder (A = 0 / base / payload, B = 0).
// The adder is split into eight 64-bit lanes. Inside a lane, a spare bit after
// every 16-bit group either kills the carry (element boundary for 2- and
// 4-byte elements) or passes it on (inside an 8-byte element).
// Timing: inputs registered, decoding combinational, output registered, so a
// line comes out one clock cycle after it is accepted (same as v1).
module bdi_decomp (
    input  wire         clk,
    input  wire         rst,
    input  wire         in_valid,
    input  wire [3:0]   in_enc,
    input  wire [31:0]  in_mask,
    input  wire [511:0] in_payload,
    output reg          out_valid,
    output reg  [511:0] out_line
);
    reg        v_r;
    reg [3:0]  enc_r;
    reg [31:0] mask_r;
    reg [511:0] pay_r;

    always @(posedge clk) begin
        if (rst) v_r <= 1'b0;
        else     v_r <= in_valid;
        enc_r  <= in_enc;
        mask_r <= in_mask;
        pay_r  <= in_payload;
    end

    // ---- operand A and B, built byte by byte ----
    wire [511:0] opa, opb;
    genvar p;
    generate
        for (p = 0; p < 64; p = p + 1) begin : gbyte
            // base bytes for 8-, 4- and 2-byte elements, gated by the mask bit
            wire [7:0] a8 = mask_r[p / 8]  ? pay_r[(p % 8) * 8 +: 8] : 8'd0;
            wire [7:0] a4 = mask_r[p / 4]  ? pay_r[(p % 4) * 8 +: 8] : 8'd0;
            wire [7:0] a2 = mask_r[p / 2]  ? pay_r[(p % 2) * 8 +: 8] : 8'd0;
            // delta bytes: byte j of element e comes from the payload, or is the
            // sign extension of the delta's top byte
            wire [7:0] b8d1 = (p % 8 < 1) ? pay_r[(8 + (p / 8) * 1 + (p % 8)) * 8 +: 8]
                                          : {8{pay_r[(8 + (p / 8) * 1) * 8 + 7]}};
            wire [7:0] b8d2 = (p % 8 < 2) ? pay_r[(8 + (p / 8) * 2 + (p % 8)) * 8 +: 8]
                                          : {8{pay_r[(8 + (p / 8) * 2 + 1) * 8 + 7]}};
            wire [7:0] b8d4 = (p % 8 < 4) ? pay_r[(8 + (p / 8) * 4 + (p % 8)) * 8 +: 8]
                                          : {8{pay_r[(8 + (p / 8) * 4 + 3) * 8 + 7]}};
            wire [7:0] b4d1 = (p % 4 < 1) ? pay_r[(4 + (p / 4) * 1 + (p % 4)) * 8 +: 8]
                                          : {8{pay_r[(4 + (p / 4) * 1) * 8 + 7]}};
            wire [7:0] b4d2 = (p % 4 < 2) ? pay_r[(4 + (p / 4) * 2 + (p % 4)) * 8 +: 8]
                                          : {8{pay_r[(4 + (p / 4) * 2 + 1) * 8 + 7]}};
            wire [7:0] b2d1 = (p % 2 < 1) ? pay_r[(2 + (p / 2) * 1 + (p % 2)) * 8 +: 8]
                                          : {8{pay_r[(2 + (p / 2) * 1) * 8 + 7]}};
            reg [7:0] a, b;
            always @(*) begin
                case (enc_r)
                    4'd0:    begin a = 8'd0;                        b = 8'd0; end
                    4'd1:    begin a = pay_r[(p % 8) * 8 +: 8];    b = 8'd0; end
                    4'd2:    begin a = a8;                          b = b8d1; end
                    4'd3:    begin a = a8;                          b = b8d2; end
                    4'd4:    begin a = a8;                          b = b8d4; end
                    4'd5:    begin a = a4;                          b = b4d1; end
                    4'd6:    begin a = a4;                          b = b4d2; end
                    4'd7:    begin a = a2;                          b = b2d1; end
                    default: begin a = pay_r[p * 8 +: 8];          b = 8'd0; end
                endcase
            end
            assign opa[p * 8 +: 8] = a;
            assign opb[p * 8 +: 8] = b;
        end
    endgenerate

    // ---- segmented adder: eight 64-bit lanes, a spare bit after each 16 bits ----
    // spare bit (a=1,b=0) passes the carry on, (a=0,b=0) kills it
    wire k2 = (enc_r == 4'd7);                    // 2-byte elements
    wire k4 = (enc_r == 4'd5) | (enc_r == 4'd6);  // 4-byte elements
    wire s16 = ~k2;                               // pass carry at bit 16 only for 4/8-byte elements
    wire s32 = ~(k2 | k4);                        // pass carry at bit 32 only for 8-byte elements
    wire s48 = ~k2;
    wire [511:0] sum;
    genvar l;
    generate
        for (l = 0; l < 8; l = l + 1) begin : glane
            wire [63:0] la = opa[l * 64 +: 64];
            wire [63:0] lb = opb[l * 64 +: 64];
            wire [66:0] xa = {la[63:48], s48, la[47:32], s32, la[31:16], s16, la[15:0]};
            wire [66:0] xb = {lb[63:48], 1'b0, lb[47:32], 1'b0, lb[31:16], 1'b0, lb[15:0]};
            wire [66:0] xs = xa + xb;
            assign sum[l * 64 +: 64] = {xs[66:51], xs[49:34], xs[32:17], xs[15:0]};
        end
    endgenerate

    always @(posedge clk) begin
        if (rst) out_valid <= 1'b0;
        else     out_valid <= v_r;
        out_line <= sum;
    end
endmodule
