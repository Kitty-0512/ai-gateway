<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

const token = ref(sessionStorage.getItem('ecommerceAdminToken') || '')
const tab = ref('products')
const products = ref([])
const orders = ref([])
const productTotal = ref(0)
const orderTotal = ref(0)
const productPage = ref(1)
const orderPage = ref(1)
const dialogVisible = ref(false)
const editingId = ref(null)
const form = reactive({ product_name: '', category: '', unit_price: 1 })
const loading = ref(false)

async function api(path, options = {}) {
  const res = await fetch('/api/ecommerce/admin' + path, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      'X-Admin-Token': token.value,
      ...(options.headers || {}),
    },
  })
  if (!res.ok) {
    let detail = '请求失败'
    try { detail = (await res.json()).detail || detail } catch { /* ignore */ }
    throw new Error(detail)
  }
  return res.json()
}

async function loadProducts() {
  if (!token.value) return
  loading.value = true
  try {
    const data = await api(`/products?page=${productPage.value}&page_size=20`)
    products.value = data.items
    productTotal.value = data.total
  } catch (e) { ElMessage.error(e.message) }
  finally { loading.value = false }
}

async function loadOrders() {
  if (!token.value) return
  loading.value = true
  try {
    const data = await api(`/orders?page=${orderPage.value}&page_size=20`)
    orders.value = data.items
    orderTotal.value = data.total
  } catch (e) { ElMessage.error(e.message) }
  finally { loading.value = false }
}

function saveToken() {
  sessionStorage.setItem('ecommerceAdminToken', token.value)
  loadProducts()
  loadOrders()
}

function openProduct(row = null) {
  editingId.value = row?.product_id ?? null
  form.product_name = row?.product_name || ''
  form.category = row?.category || ''
  form.unit_price = row?.unit_price || 1
  dialogVisible.value = true
}

async function saveProduct() {
  if (!form.product_name.trim() || !form.category.trim() || Number(form.unit_price) <= 0) {
    ElMessage.warning('请填写商品名称、类目和有效价格')
    return
  }
  try {
    await api(editingId.value ? `/products/${editingId.value}` : '/products', {
      method: editingId.value ? 'PUT' : 'POST',
      body: JSON.stringify(form),
    })
    dialogVisible.value = false
    ElMessage.success('保存成功')
    loadProducts()
  } catch (e) { ElMessage.error(e.message) }
}

async function deleteProduct(row) {
  try {
    await ElMessageBox.confirm(`确定删除“${row.product_name}”吗？`, '确认删除')
    await api(`/products/${row.product_id}`, { method: 'DELETE' })
    ElMessage.success('已删除')
    loadProducts()
  } catch (e) {
    if (e !== 'cancel') ElMessage.error(e.message || String(e))
  }
}

async function changeStatus(row, status) {
  try {
    await api(`/orders/${row.order_id}/status`, {
      method: 'PATCH', body: JSON.stringify({ status }),
    })
    ElMessage.success('订单状态已更新')
    loadOrders()
  } catch (e) { ElMessage.error(e.message) }
}

onMounted(() => { if (token.value) { loadProducts(); loadOrders() } })
</script>

<template>
  <div class="page">
    <h1>电商后台管理</h1>
    <p class="hint">管理演示商品与订单状态。修改会影响后续自然语言查询结果。</p>
    <div class="auth">
      <el-input v-model="token" type="password" show-password placeholder="输入 backend/.env 中的 ECOMMERCE_ADMIN_TOKEN" />
      <el-button type="primary" @click="saveToken">连接</el-button>
    </div>

    <el-tabs v-model="tab">
      <el-tab-pane label="商品管理" name="products">
        <div class="actions"><el-button type="primary" @click="openProduct()">新增商品</el-button><el-button @click="loadProducts">刷新</el-button></div>
        <el-table :data="products" v-loading="loading" stripe>
          <el-table-column prop="product_id" label="商品编号" width="110" />
          <el-table-column prop="product_name" label="商品名称" />
          <el-table-column prop="category" label="类目" />
          <el-table-column prop="unit_price" label="标价（元）" />
          <el-table-column label="操作" width="170">
            <template #default="{ row }">
              <el-button link type="primary" @click="openProduct(row)">编辑</el-button>
              <el-button link type="danger" @click="deleteProduct(row)">删除</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-pagination v-model:current-page="productPage" :page-size="20" :total="productTotal" layout="prev, pager, next" @current-change="loadProducts" />
      </el-tab-pane>
      <el-tab-pane label="订单管理" name="orders">
        <div class="actions"><el-button @click="loadOrders">刷新</el-button></div>
        <el-table :data="orders" v-loading="loading" stripe>
          <el-table-column prop="order_id" label="订单编号" width="110" />
          <el-table-column prop="user_id" label="用户编号" width="110" />
          <el-table-column prop="order_date" label="日期" />
          <el-table-column prop="paid_amount" label="实付金额（元）" />
          <el-table-column prop="status" label="状态">
            <template #default="{ row }">
              <el-select :model-value="row.status" @change="value => changeStatus(row, value)">
                <el-option label="已支付" value="paid" />
                <el-option label="已退款" value="refunded" />
                <el-option label="已取消" value="cancelled" />
              </el-select>
            </template>
          </el-table-column>
        </el-table>
        <el-pagination v-model:current-page="orderPage" :page-size="20" :total="orderTotal" layout="prev, pager, next" @current-change="loadOrders" />
      </el-tab-pane>
    </el-tabs>

    <el-dialog v-model="dialogVisible" :title="editingId ? '编辑商品' : '新增商品'" width="420px">
      <el-form label-width="85px">
        <el-form-item label="商品名称"><el-input v-model="form.product_name" /></el-form-item>
        <el-form-item label="类目"><el-input v-model="form.category" /></el-form-item>
        <el-form-item label="标价"><el-input-number v-model="form.unit_price" :min="0.01" :precision="2" /></el-form-item>
      </el-form>
      <template #footer><el-button @click="dialogVisible = false">取消</el-button><el-button type="primary" @click="saveProduct">保存</el-button></template>
    </el-dialog>
  </div>
</template>

<style scoped>
.page { padding: 28px; max-width: 1200px; margin: auto; }
h1 { font-size: 24px; margin: 0 0 8px; }
.hint { color: #64748b; margin-bottom: 20px; }
.auth { display: flex; gap: 10px; max-width: 600px; margin-bottom: 20px; }
.actions { display: flex; gap: 8px; margin-bottom: 12px; }
.el-pagination { margin-top: 16px; justify-content: flex-end; }
</style>
