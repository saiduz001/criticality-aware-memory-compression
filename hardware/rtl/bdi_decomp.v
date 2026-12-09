// BDI (Base-Delta-Immediate) decompressor for one 64-byte line.
// Encodings (Pekhimenko et al., PACT 2012):
//   0 = all zeros, 1 = repeated 8-byte value,
//   2 = B8D1, 3 = B8D2, 4 = B8D4, 5 = B4D1, 6 = B4D2, 7 = B2D1, 15 = uncompressed.
// Payload layout (little endian): explicit base first, then the deltas.
// mask[i] = 1 -> element i = base + delta,  mask[i] = 0 -> element i = 0 + delta.
// Timing: inputs are registered, decoding is combinational, output is registered,
// so a line comes out one clock cycle after it is accepted.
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

    // ---- candidate outputs for every encoding (computed in parallel) ----
    wire [63:0] b8 = pay_r[63:0];
    wire [31:0] b4 = pay_r[31:0];
    wire [15:0] b2 = pay_r[15:0];

    wire [511:0] r_rep, r_b8d1, r_b8d2, r_b8d4, r_b4d1, r_b4d2, r_b2d1;
    genvar i;
    generate
        for (i = 0; i < 8; i = i + 1) begin : g8
            wire [63:0] d1 = {{56{pay_r[64 + i*8  + 7]}},  pay_r[64 + i*8  +: 8]};
            wire [63:0] d2 = {{48{pay_r[64 + i*16 + 15]}}, pay_r[64 + i*16 +: 16]};
            wire [63:0] d4 = {{32{pay_r[64 + i*32 + 31]}}, pay_r[64 + i*32 +: 32]};
            wire [63:0] bs = mask_r[i] ? b8 : 64'd0;
            assign r_rep [i*64 +: 64] = b8;
            assign r_b8d1[i*64 +: 64] = bs + d1;
            assign r_b8d2[i*64 +: 64] = bs + d2;
            assign r_b8d4[i*64 +: 64] = bs + d4;
        end
        for (i = 0; i < 16; i = i + 1) begin : g4
            wire [31:0] d1 = {{24{pay_r[32 + i*8  + 7]}},  pay_r[32 + i*8  +: 8]};
            wire [31:0] d2 = {{16{pay_r[32 + i*16 + 15]}}, pay_r[32 + i*16 +: 16]};
            wire [31:0] bs = mask_r[i] ? b4 : 32'd0;
            assign r_b4d1[i*32 +: 32] = bs + d1;
            assign r_b4d2[i*32 +: 32] = bs + d2;
        end
        for (i = 0; i < 32; i = i + 1) begin : g2
            wire [15:0] d1 = {{8{pay_r[16 + i*8 + 7]}}, pay_r[16 + i*8 +: 8]};
            wire [15:0] bs = mask_r[i] ? b2 : 16'd0;
            assign r_b2d1[i*16 +: 16] = bs + d1;
        end
    endgenerate

    reg [511:0] line_c;
    always @(*) begin
        case (enc_r)
            4'd0:    line_c = 512'd0;
            4'd1:    line_c = r_rep;
            4'd2:    line_c = r_b8d1;
            4'd3:    line_c = r_b8d2;
            4'd4:    line_c = r_b8d4;
            4'd5:    line_c = r_b4d1;
            4'd6:    line_c = r_b4d2;
            4'd7:    line_c = r_b2d1;
            default: line_c = pay_r;          // uncompressed
        endcase
    end

    always @(posedge clk) begin
        if (rst) out_valid <= 1'b0;
        else     out_valid <= v_r;
        out_line <= line_c;
    end
endmodule
