#include <hip/hip_runtime.h>

extern "C" __global__ void tiled_matmul(
    const float* __restrict__ A,
    const float* __restrict__ B,
    float* __restrict__ C,
    int N
) {
    __shared__ float tile_a[16][16];
    __shared__ float tile_b[16][16];

    int tx = threadIdx.x;
    int ty = threadIdx.y;
    int row = blockIdx.y * 16 + ty;
    int col = blockIdx.x * 16 + tx;

    float acc = 0.0f;
    for (int k = 0; k < N; k += 16) {
        tile_a[ty][tx] = A[row * N + (k + tx)];
        tile_b[ty][tx] = B[(k + ty) * N + col];
        __syncthreads();

        for (int i = 0; i < 16; ++i) {
            acc += tile_a[ty][i] * tile_b[i][tx];
        }
        __syncthreads();
    }

    if (row < N && col < N) {
        C[row * N + col] = acc;
    }
}
