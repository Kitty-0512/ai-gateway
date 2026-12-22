<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { login } from '@/auth'

const router = useRouter()
const selectedRole = ref('admin')
const password = ref('')
const error = ref('')
const busy = ref(false)
const roles = [
  { id: 'admin', name: '管理员', desc: '查询与数据管理' },
  { id: 'analyst', name: '分析员', desc: '查询与图表分析' },
  { id: 'viewer', name: '访客', desc: '查看经营概览' },
]
async function submit() {
  if (!password.value || busy.value) return
  busy.value = true; error.value = ''
  try { await login(selectedRole.value, password.value); router.replace('/dashboard') }
  catch (cause) { error.value = cause.message }
  finally { busy.value = false }
}
</script>

<template>
  <div class="login-page">
    <div class="login-brand"><span class="mark">序</span><span>商序<small>COMMERCE INTELLIGENCE</small></span><router-link class="shop-link" to="/shop">逛逛演示商城 ↗</router-link></div>
    <div class="login-frame">
      <div class="intro"><div class="kicker">COMMERCE / SIGN IN</div><h1>让数据回答<br>经营中的问题。</h1><p>订单、商品与销售数据集中呈现。选择你的工作角色，继续进入分析空间。</p><div class="intro-foot">电商智能数据查询系统 <span>01 — 03</span></div></div>
      <form class="login-card" @submit.prevent="submit"><div class="kicker">WELCOME BACK</div><h2>登录工作台</h2><p>请选择你的访问角色</p><div class="roles"><button v-for="item in roles" :key="item.id" type="button" :class="{ active: selectedRole === item.id }" @click="selectedRole = item.id"><span class="radio"></span><span><strong>{{ item.name }}</strong><small>{{ item.desc }}</small></span></button></div><label for="password">登录密码</label><input id="password" v-model="password" type="password" autocomplete="current-password" placeholder="输入当前角色的密码" required><div v-if="error" class="error" role="alert">{{ error }}</div><button class="submit" type="submit" :disabled="busy">{{ busy ? '正在登录…' : '进入工作台' }} <span>↗</span></button><div class="card-foot">账号由项目管理员在服务端配置</div></form>
    </div>
  </div>
</template>

<style scoped>
.login-page{min-height:100vh;background:#f5f8f3;color:#223529;padding:30px clamp(22px,5vw,80px);font-family:'Segoe UI','Noto Sans SC',sans-serif}.login-brand{display:flex;align-items:center;gap:11px;font-weight:650;font-size:18px;letter-spacing:.07em}.mark{display:grid;place-items:center;width:38px;height:38px;background:#1e6c50;color:#fff;border-radius:8px;font:20px Georgia,serif}.login-brand small{display:block;font-size:8px;letter-spacing:.14em;color:#99a89b;margin-top:2px}.login-frame{max-width:1100px;min-height:calc(100vh - 120px);margin:auto;display:grid;grid-template-columns:1fr 430px;gap:10%;align-items:center}.kicker{font-size:10px;font-weight:700;letter-spacing:.18em;color:#85a58d}.intro h1{font:500 clamp(42px,4.2vw,65px)/1.27 Georgia,'Noto Serif SC',serif;letter-spacing:-.055em;margin:24px 0}.intro p{max-width:380px;color:#829185;font-size:14px;line-height:1.9}.intro-foot{border-top:1px solid #d9e4d8;margin-top:100px;padding-top:18px;display:flex;justify-content:space-between;color:#99a99b;font-size:11px;max-width:400px}.login-card{background:#fff;border:1px solid #e1e8df;border-radius:11px;padding:38px 38px 32px;box-shadow:0 18px 60px rgba(35,64,43,.045)}.login-card h2{font-size:25px;letter-spacing:-.035em;margin:10px 0 6px}.login-card>p{font-size:12px;color:#93a196;margin:0 0 25px}.roles{display:grid;gap:8px;margin-bottom:27px}.roles button{border:1px solid #e3e9e2;background:#fff;border-radius:7px;padding:12px;display:flex;gap:12px;align-items:center;text-align:left;color:#304337;cursor:pointer}.roles button.active{border-color:#297b59;background:#f2f8f1}.radio{width:16px;height:16px;border-radius:50%;border:1px solid #b9c7ba;flex:none}.active .radio{border:5px solid #237654}.roles strong,.roles small{display:block}.roles strong{font-size:12px}.roles small{font-size:10px;color:#9aaa9b;margin-top:2px}.login-card label{display:block;font-size:11px;font-weight:600;margin-bottom:8px}.login-card input{width:100%;height:43px;border:1px solid #dce5da;border-radius:6px;padding:0 13px;font:13px inherit;outline:none}.login-card input:focus{border-color:#277a58}.error{font-size:11px;color:#b34235;margin-top:9px}.submit{width:100%;height:44px;margin-top:18px;background:#1d7055;border:0;border-radius:6px;color:#fff;font:600 12px inherit;cursor:pointer;display:flex;align-items:center;justify-content:space-between;padding:0 17px}.submit:disabled{opacity:.6}.card-foot{font-size:10px;color:#a4b0a4;text-align:center;margin-top:18px}@media(max-width:850px){.login-frame{grid-template-columns:1fr;gap:30px;max-width:500px;padding-top:50px}.intro-foot{display:none}.intro h1{font-size:38px}.login-card{padding:28px}}
.shop-link{margin-left:auto;font-size:12px;letter-spacing:0;color:#1d7055;text-decoration:none}
</style>
